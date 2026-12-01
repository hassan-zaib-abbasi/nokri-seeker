import asyncio
import secrets

import typer

from app import bootstrap
from app.core.config import get_settings
from app.core.crypto import generate_key
from app.core.errors import ConflictError
from app.modules.roles.public import RolesPort
from app.modules.users.public import NewUser, UsersPort

cli = typer.Typer(help="Nokri Seeker management commands", no_args_is_help=True)


async def _seed_admin() -> str:
    settings = get_settings()
    if not (
        settings.FIRST_ADMIN_EMAIL
        and settings.FIRST_ADMIN_PASSWORD
        and settings.FIRST_ADMIN_FULL_NAME
    ):
        raise typer.BadParameter(
            "Set FIRST_ADMIN_EMAIL, FIRST_ADMIN_PASSWORD and FIRST_ADMIN_FULL_NAME in .env"
        )
    container, manifests = bootstrap.build(settings)
    await bootstrap.start(container, manifests)
    try:
        users = container.resolve(UsersPort)  # type: ignore[type-abstract]
        await users.create(
            NewUser(
                email=settings.FIRST_ADMIN_EMAIL,
                full_name=settings.FIRST_ADMIN_FULL_NAME,
                roles=[settings.ADMIN_ROLE_KEY],
                password=settings.FIRST_ADMIN_PASSWORD.get_secret_value(),
                must_change_password=True,
            )
        )
        return (
            f"Admin {settings.FIRST_ADMIN_EMAIL} created. "
            "The password must be changed on first login."
        )
    except ConflictError:
        return f"Admin {settings.FIRST_ADMIN_EMAIL} already exists; nothing to do."
    finally:
        await bootstrap.stop(container, manifests)


async def _seed_roles() -> int:
    container, manifests = bootstrap.build(get_settings())
    await bootstrap.start(container, manifests)
    try:
        return await container.resolve(RolesPort).seed()  # type: ignore[type-abstract]
    finally:
        await bootstrap.stop(container, manifests)


@cli.command("seed-admin")
def seed_admin() -> None:
    """Create the first administrator from FIRST_ADMIN_* values (idempotent)."""
    typer.echo(asyncio.run(_seed_admin()))


@cli.command("seed-roles")
def seed_roles() -> None:
    """Insert roles from the seed file that do not exist yet."""
    typer.echo(f"{asyncio.run(_seed_roles())} new role(s) created.")


BENCHMARK_PROFILE = (
    "Senior Python backend engineer: FastAPI, Django, PostgreSQL, AWS, microservices"
)
BENCHMARK_JOBS = [
    "Backend Engineer (Python/FastAPI) building payment APIs on AWS with PostgreSQL",
    "Senior Django developer for a logistics platform, REST APIs, Celery, Redis",
    "Frontend React engineer with TypeScript and design systems",
    "Data analyst with SQL, Power BI and stakeholder reporting",
    "iOS developer, Swift and SwiftUI, mobile banking app",
    "DevOps engineer: Kubernetes, Terraform, CI/CD pipelines on Azure",
]


@cli.command("benchmark-embeddings")
def benchmark_embeddings(
    rounds: int = typer.Option(3, help="Timing rounds for the dense model")
) -> None:
    """Compare the local embedding model with TF-IDF on this machine (speed and ranking)."""
    import time

    import numpy as np

    from app.modules.embeddings.providers import embedding_providers
    from app.modules.embeddings.tfidf import tfidf_similarities

    settings = get_settings()
    tfidf_started = time.perf_counter()
    tfidf_scores = tfidf_similarities(BENCHMARK_PROFILE, BENCHMARK_JOBS)
    typer.echo(
        f"TF-IDF: {(time.perf_counter() - tfidf_started) * 1000:.2f} ms "
        f"for {len(BENCHMARK_JOBS)} jobs"
    )

    provider = embedding_providers.get("fastembed")(settings)
    load_started = time.perf_counter()
    provider.embed(["warm up"])
    typer.echo(
        f"fastembed ({settings.EMBEDDING_MODEL}): "
        f"model load {time.perf_counter() - load_started:.1f} s "
        f"(first run downloads it to {settings.EMBEDDING_CACHE_DIR})"
    )
    texts = [BENCHMARK_PROFILE, *BENCHMARK_JOBS]
    timings = []
    vectors: list[list[float]] = []
    for _ in range(rounds):
        started = time.perf_counter()
        vectors = provider.embed(texts)
        timings.append((time.perf_counter() - started) * 1000 / len(texts))
    query, docs = np.asarray(vectors[0]), [np.asarray(v) for v in vectors[1:]]
    dense_scores = [
        float(np.dot(query, d) / (np.linalg.norm(query) * np.linalg.norm(d))) for d in docs
    ]
    ms = sum(timings) / len(timings)
    typer.echo(
        f"fastembed: {ms:.1f} ms per text on {settings.EMBEDDING_THREADS} thread(s) "
        f"(fallback threshold {settings.EMBEDDING_SLOW_MS_PER_TEXT} ms)"
    )
    typer.echo("\nRanking (dense | tf-idf):")
    for job, dense, sparse in sorted(
        zip(BENCHMARK_JOBS, dense_scores, tfidf_scores, strict=True), key=lambda r: -r[1]
    ):
        typer.echo(f"  {dense:5.2f} | {sparse:5.2f}  {job[:70]}")
    verdict = (
        "fastembed is fine here"
        if ms <= settings.EMBEDDING_SLOW_MS_PER_TEXT
        else "use EMBEDDING_PROVIDER=tfidf"
    )
    typer.echo(f"\nVerdict: {verdict}")


@cli.command("generate-secrets")
def generate_secrets() -> None:
    """Print fresh values for JWT_SECRET_KEY and ENCRYPTION_KEYS."""
    typer.echo(f"JWT_SECRET_KEY={secrets.token_urlsafe(48)}")
    typer.echo(f"ENCRYPTION_KEYS={generate_key()}")


if __name__ == "__main__":
    cli()
