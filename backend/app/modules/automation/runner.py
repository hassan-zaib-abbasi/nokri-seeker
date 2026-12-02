"""Browser runners. The Indeed runner drives the user's own Chrome over the DevTools protocol.

Nothing here stores credentials: the user logs in to the board in that Chrome, the runner
only reuses the session. Every step has a timeout and reports what it could not do, so an
unanswered screener question becomes a `needs_input` item instead of a half-submitted form.
"""

from __future__ import annotations

import asyncio
import re
import sys
import threading
from collections.abc import Coroutine
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Protocol, TypeVar
from urllib.parse import quote_plus

from pydantic import BaseModel

from app.core.logging import get_logger
from app.modules.automation.public import RelocationAnswer, ScreenerAnswers

logger = get_logger(__name__)

ApplyOutcome = Literal["applied", "ready", "needs_input", "skipped", "error"]
T = TypeVar("T")


class JobCard(BaseModel):
    external_id: str
    title: str
    company: str
    location: str | None = None
    url: str
    salary: str | None = None
    easy_apply: bool = False
    snippet: str = ""


class BoardAccessError(RuntimeError):
    """The job board blocked the session (login wall or bot check); a person must act."""


@dataclass
class ApplyResult:
    outcome: ApplyOutcome
    reason: str | None = None
    questions: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Contact:
    full_name: str
    email: str


class BrowserRunner(Protocol):
    async def search(
        self, keywords: str, location: str, radius_km: int, pages: int
    ) -> list[JobCard]: ...

    async def apply(
        self,
        card: JobCard,
        cv_path: Path | None,
        answers: ScreenerAnswers,
        contact: Contact,
        submit: bool,
    ) -> ApplyResult: ...

    async def close(self) -> None: ...


class RunnerProvider(Protocol):
    async def open(self, cdp_url: str) -> BrowserRunner: ...


# --- Indeed (pk.indeed.com) ---------------------------------------------------------------

CARDS_JS = """() => [...document.querySelectorAll('[data-jk]')].map(a => {
    const card = a.closest('li') || a.closest('div.job_seen_beacon') || a.parentElement.parentElement;
    const titleEl = card && card.querySelector('[class*=jobTitle]');
    const title = ((a.innerText || '').trim().split('\\n')[0]) || (titleEl ? titleEl.innerText.trim() : '');
    return {title, jk: a.getAttribute('data-jk') || '', text: card ? card.innerText : ''};
})"""

QUESTIONS_JS = """() => {
    const out = [];
    const seen = new Set();
    const labelFor = (el) => {
        if (el.labels && el.labels.length) return el.labels[0].innerText;
        const fs = el.closest('fieldset');
        const legend = fs && fs.querySelector('legend');
        if (legend) return legend.innerText;
        let node = el.closest('div');
        for (let i = 0; i < 6 && node; i++) {
            const lbl = node.querySelector('label, legend, [id$=-label], span');
            if (lbl && lbl.innerText && lbl.innerText.trim().length > 3) return lbl.innerText;
            node = node.parentElement;
        }
        return el.getAttribute('aria-label') || el.placeholder || '';
    };
    for (const el of document.querySelectorAll('input, textarea, select')) {
        if (!el.offsetParent && el.type !== 'radio' && el.type !== 'checkbox') continue;
        if (['hidden', 'submit', 'button', 'file', 'search'].includes(el.type)) continue;
        if (/hp_field|honeypot/i.test(el.name || '') ) continue;
        const name = el.name || el.id;
        const key = (el.type === 'radio' || el.type === 'checkbox') ? name : (name + ':' + el.id);
        const label = (labelFor(el) || '').replace(/\\s+/g, ' ').trim();
        if (el.type === 'radio' || el.type === 'checkbox') {
            const optionLabel = el.closest('label') ? el.closest('label').innerText.trim() : (el.nextElementSibling ? el.nextElementSibling.innerText.trim() : el.value);
            let q = out.find(o => o.key === key);
            if (!q) { q = {key, type: el.type, label, options: [], required: !!el.required, name}; out.push(q); }
            q.options.push({value: el.value, label: optionLabel, checked: el.checked});
            continue;
        }
        if (seen.has(key)) continue;
        seen.add(key);
        out.push({key, type: el.tagName === 'SELECT' ? 'select' : (el.tagName === 'TEXTAREA' ? 'textarea' : el.type), label, options: el.tagName === 'SELECT' ? [...el.options].map(o => ({value: o.value, label: o.text, checked: o.selected})) : [], required: !!el.required || /\\*/.test(label), name, value: el.value || ''});
    }
    return out;
}"""

SET_VALUE_JS = """([selector, value]) => {
    const el = document.querySelector(selector);
    if (!el) return false;
    const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
    setter.call(el, value);
    el.dispatchEvent(new Event('input', {bubbles: true}));
    el.dispatchEvent(new Event('change', {bubbles: true}));
    return true;
}"""


def _css_escape(value: str) -> str:
    return re.sub(r'(["\\])', r"\\\1", value)


class IndeedRunner:
    """Playwright runner attached to a Chrome started with --remote-debugging-port."""

    base_url = "https://pk.indeed.com"

    def __init__(self, cdp_url: str, step_timeout: float) -> None:
        self._cdp_url = cdp_url
        self._timeout = step_timeout
        self._pw: Any = None
        self._browser: Any = None
        self._page: Any = None

    async def connect(self) -> None:
        from playwright.async_api import async_playwright

        self._pw = await async_playwright().start()
        self._browser = await self._pw.chromium.connect_over_cdp(self._cdp_url)
        context = self._browser.contexts[0] if self._browser.contexts else None
        if context is None:
            context = await self._browser.new_context()
        self._page = await context.new_page()
        self._page.set_default_timeout(self._timeout * 1000)

    async def close(self) -> None:
        try:
            if self._page is not None:
                await self._page.close()
        finally:
            if self._pw is not None:
                await self._pw.stop()

    # -- search ----------------------------------------------------------------------------

    async def search(
        self, keywords: str, location: str, radius_km: int, pages: int
    ) -> list[JobCard]:
        cards: list[JobCard] = []
        seen: set[str] = set()
        for index in range(pages):
            url = (
                f"{self.base_url}/jobs?q={quote_plus(keywords)}&l={quote_plus(location)}"
                f"&radius={radius_km}&sort=date&start={index * 10}"
            )
            await self._page.goto(url, wait_until="domcontentloaded")
            await asyncio.sleep(3)
            await self._check_access()
            raw = await self._page.evaluate(CARDS_JS)
            for entry in raw:
                jk = entry.get("jk") or ""
                if not jk or jk in seen:
                    continue
                seen.add(jk)
                cards.append(_parse_card(jk, entry.get("title", ""), entry.get("text", "")))
            if len(raw) < 10:
                break
        return cards

    # -- apply -----------------------------------------------------------------------------

    async def apply(
        self,
        card: JobCard,
        cv_path: Path | None,
        answers: ScreenerAnswers,
        contact: Contact,
        submit: bool,
    ) -> ApplyResult:
        page = self._page
        await page.goto(card.url, wait_until="domcontentloaded")
        await asyncio.sleep(2)
        await self._check_access()
        clicked = await page.evaluate("""() => {
                const b = [...document.querySelectorAll('button, a')].find(e => e.offsetParent
                    && /Apply with Indeed|Apply now/i.test(e.innerText) && !/company site/i.test(e.innerText));
                if (!b) return false; b.click(); return true;
            }""")
        if not clicked:
            return ApplyResult("skipped", "No Indeed Apply button (company-site application)")
        await asyncio.sleep(5)
        if "smartapply" not in page.url:
            # Some flows open a new tab; adopt it.
            for candidate in page.context.pages:
                if "smartapply" in candidate.url:
                    page = self._page = candidate
                    break
        if "smartapply" not in page.url:
            return ApplyResult("error", f"Apply flow did not open (at {page.url[:80]})")

        for _ in range(8):
            url = page.url
            if "post-apply" in url:
                return ApplyResult("applied")
            if "resume" in url:
                await self._resume_step(cv_path)
            elif "questions" in url or "work-experience" in url or "contact" in url:
                unanswered = await self._questions_step(answers, contact)
                if unanswered:
                    await self._save_and_close()
                    return ApplyResult(
                        "needs_input", "Employer questions need your answers", unanswered
                    )
            elif "review" in url:
                return await self._review_step(submit)
            else:
                await self._continue()
            await asyncio.sleep(4)
        return ApplyResult("error", f"Apply flow did not finish (stuck at {page.url[:80]})")

    async def _check_access(self) -> None:
        """Stop the run when Indeed shows a bot check or a login wall.

        The runner never tries to get past these: the user completes them by hand in the
        connected Chrome window and starts the run again.
        """
        url = self._page.url
        if "secure.indeed.com" in url or "/login" in url or "/auth" in url:
            raise BoardAccessError(
                "Indeed is asking you to sign in. Sign in to Indeed in the connected Chrome "
                "window, then run again."
            )
        title = (await self._page.title()) or ""
        text = await self._page.evaluate(
            "() => (document.body ? document.body.innerText.slice(0, 1500) : '')"
        )
        if (
            "just a moment" in title.lower()
            or "Additional Verification Required" in text
            or "Verify you are human" in text
            or "cf-chl" in url
        ):
            raise BoardAccessError(
                "Indeed is showing a verification check (Cloudflare). Open Indeed in the "
                "connected Chrome window, complete the check yourself, wait a while before "
                "running again, and keep daily volume low."
            )

    async def _resume_step(self, cv_path: Path | None) -> None:
        page = self._page
        if cv_path is not None:
            inputs = page.locator("input[type=file]")
            if await inputs.count():
                await inputs.first.set_input_files(str(cv_path))
                await asyncio.sleep(5)
        radio = page.locator("input[type=radio][value=file]")
        if await radio.count():
            await radio.first.check(force=True)
        await self._continue()

    async def _questions_step(self, answers: ScreenerAnswers, contact: Contact) -> list[str]:
        page = self._page
        questions: list[dict[str, Any]] = await page.evaluate(QUESTIONS_JS)
        unanswered: list[str] = []
        for q in questions:
            label = str(q.get("label") or "")
            qtype = str(q.get("type") or "")
            if qtype in ("radio", "checkbox"):
                option = _choose_option(label, q.get("options", []), answers)
                if option is None:
                    if q.get("required") and not any(o.get("checked") for o in q["options"]):
                        unanswered.append(label or q["key"])
                    continue
                selector = f'input[name="{_css_escape(q["name"])}"][value="{_css_escape(option)}"]'
                target = page.locator(selector).first
                if await target.count():
                    await target.check(force=True)
                continue
            if qtype == "select":
                option = _choose_option(label, q.get("options", []), answers)
                if option is None:
                    if q.get("required"):
                        unanswered.append(label or q["key"])
                    continue
                await page.locator(f'select[name="{_css_escape(q["name"])}"]').first.select_option(
                    option
                )
                continue
            if str(q.get("value") or "").strip():
                continue  # pre-filled by Indeed from an earlier application
            answer = _text_answer(label, answers, contact)
            if answer is None:
                if q.get("required", True):
                    unanswered.append(label or q["key"])
                continue
            selector = f'[name="{_css_escape(q["name"])}"]' if q.get("name") else f'#{q["key"]}'
            ok = await page.evaluate(SET_VALUE_JS, [selector, answer])
            if not ok:
                unanswered.append(label or q["key"])
        if unanswered:
            return unanswered
        await self._continue()
        return []

    async def _review_step(self, submit: bool) -> ApplyResult:
        page = self._page
        for _ in range(10):
            ready = await page.evaluate(
                """() => !![...document.querySelectorAll('button')].find(b => b.offsetParent
                    && /Submit your application/.test(b.innerText))"""
            )
            if ready:
                break
            await asyncio.sleep(5)
        else:
            return ApplyResult("error", "Review step never became ready")
        if not submit:
            await self._save_and_close()
            return ApplyResult("ready", "Stopped before submit (dry run)")
        await page.evaluate(
            """() => [...document.querySelectorAll('button')].find(b => b.offsetParent
                && /Submit your application/.test(b.innerText)).click()"""
        )
        for _ in range(10):
            await asyncio.sleep(3)
            if "post-apply" in page.url:
                return ApplyResult("applied")
            dialog = await page.evaluate(
                """() => { const d = document.querySelector('[role=dialog]'); if (!d) return false;
                    const cb = d.querySelector('input[type=checkbox]'); if (cb && !cb.checked) cb.click();
                    const go = [...d.querySelectorAll('button')].find(b => /Continue|Yes/i.test(b.innerText));
                    if (go) go.click(); return true; }"""
            )
            if dialog:
                continue
        return ApplyResult("error", f"Submit did not confirm (at {page.url[:80]})")

    async def _continue(self) -> None:
        await self._page.evaluate(
            """() => { const b = [...document.querySelectorAll('button')].find(e => e.offsetParent
                && /^Continue$/.test(e.innerText.trim())); if (b) b.click(); return !!b; }"""
        )

    async def _save_and_close(self) -> None:
        await self._page.evaluate(
            """() => { const b = [...document.querySelectorAll('button')].find(e => e.offsetParent
                && /Save and close/i.test(e.innerText)); if (b) b.click(); return !!b; }"""
        )


def _parse_card(jk: str, title: str, text: str) -> JobCard:
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    company = ""
    for line in lines[1:4]:
        if line not in ("Easily apply", title) and not re.match(r"^Rs\s?\d", line):
            company = line
            break
    location = next(
        (
            line
            for line in lines
            if re.match(r"^(Islamabad|Rawalpindi|Lahore|Karachi|Remote|Pakistan)", line)
        ),
        None,
    )
    salary_match = re.search(r"(Rs\s?[\d,]+[^\n]*)", text)
    return JobCard(
        external_id=jk,
        title=title or "(untitled)",
        company=company or "(unknown)",
        location=location,
        url=f"https://pk.indeed.com/viewjob?jk={jk}",
        salary=salary_match.group(1) if salary_match else None,
        easy_apply="Easily apply" in text,
        snippet=re.sub(r"\s+", " ", text)[:300],
    )


def _text_answer(label: str, answers: ScreenerAnswers, contact: Contact) -> str | None:
    low = label.lower()
    for needle, value in answers.extra.items():
        if needle.lower() in low:
            return value
    if "cover letter" in low:
        return answers.cover_letter
    if "email" in low:
        return contact.email
    if "full name" in low or low.startswith("name"):
        return contact.full_name
    if "phone" in low or "mobile" in low:
        return answers.phone
    if "years" in low or "experience" in low:
        return str(answers.years_experience) if answers.years_experience is not None else None
    if "current" in low and ("salary" in low or "package" in low or "ctc" in low):
        return answers.current_salary
    if "expected" in low and ("salary" in low or "package" in low or "ctc" in low):
        return answers.expected_salary
    if "notice" in low or "how soon" in low or "join" in low or "start" in low:
        return answers.notice_period
    if "shift" in low or "night" in low or "evening" in low:
        return "Yes" if answers.night_shift_ok else "No"
    if "onsite" in low or "on-site" in low or "office" in low:
        return "Yes" if answers.onsite_ok else "No"
    return None


def _choose_option(
    label: str, options: list[dict[str, Any]], answers: ScreenerAnswers
) -> str | None:
    low = label.lower()
    texts = [(str(o.get("value")), str(o.get("label") or "").lower()) for o in options]

    def pick(pred: Any) -> str | None:
        return next((v for v, t in texts if pred(t)), None)

    if "relocat" in low or "based in" in low:
        wanted = {
            RelocationAnswer.BASED_HERE: ("based in", "already"),
            RelocationAnswer.OPEN: ("open to relocat",),
            RelocationAnswer.NOT_OPEN: ("not open",),
        }[answers.relocation]
        return pick(lambda t: any(w in t for w in wanted))
    yes = pick(lambda t: t in ("true", "yes") or t.startswith("yes"))
    no = pick(lambda t: t in ("false", "no") or t.startswith("no"))
    if yes is None and no is None:
        for needle, value in answers.extra.items():
            if needle.lower() in low:
                return pick(lambda t, v=value.lower(): v in t)
        return None
    if "shift" in low or "night" in low or "evening" in low:
        return yes if answers.night_shift_ok else no
    if "onsite" in low or "on-site" in low or "office" in low or "full-time" in low:
        return yes if answers.onsite_ok else no
    if "relocat" in low:
        return yes if answers.relocation is not RelocationAnswer.NOT_OPEN else no
    return yes  # authorised to work, available, etc.


class _LoopThread:
    """A private event loop on its own thread.

    Playwright starts its driver as a subprocess. On Windows the server's loop is often a
    SelectorEventLoop (uvicorn --reload), which cannot create subprocesses, so the browser
    work runs on a Proactor loop of its own and the server just awaits the results.
    """

    def __init__(self) -> None:
        if sys.platform == "win32":
            self.loop: asyncio.AbstractEventLoop = asyncio.ProactorEventLoop()
        else:
            self.loop = asyncio.new_event_loop()
        self._thread = threading.Thread(
            target=self.loop.run_forever, name="automation-browser", daemon=True
        )
        self._thread.start()

    async def run(self, coro: Coroutine[Any, Any, T]) -> T:
        return await asyncio.wrap_future(asyncio.run_coroutine_threadsafe(coro, self.loop))

    def stop(self) -> None:
        self.loop.call_soon_threadsafe(self.loop.stop)
        self._thread.join(timeout=10)
        if not self.loop.is_running():
            self.loop.close()


class ThreadedRunner:
    """Runs every IndeedRunner call on the browser thread."""

    def __init__(self, inner: IndeedRunner, thread: _LoopThread) -> None:
        self._inner = inner
        self._thread = thread

    async def search(
        self, keywords: str, location: str, radius_km: int, pages: int
    ) -> list[JobCard]:
        return await self._thread.run(self._inner.search(keywords, location, radius_km, pages))

    async def apply(
        self,
        card: JobCard,
        cv_path: Path | None,
        answers: ScreenerAnswers,
        contact: Contact,
        submit: bool,
    ) -> ApplyResult:
        return await self._thread.run(self._inner.apply(card, cv_path, answers, contact, submit))

    async def close(self) -> None:
        try:
            await self._thread.run(self._inner.close())
        finally:
            self._thread.stop()


class PlaywrightRunnerProvider:
    def __init__(self, step_timeout: float) -> None:
        self._timeout = step_timeout

    async def open(self, cdp_url: str) -> BrowserRunner:
        thread = _LoopThread()
        runner = IndeedRunner(cdp_url, self._timeout)
        try:
            await thread.run(runner.connect())
        except BaseException:
            thread.stop()
            raise
        return ThreadedRunner(runner, thread)
