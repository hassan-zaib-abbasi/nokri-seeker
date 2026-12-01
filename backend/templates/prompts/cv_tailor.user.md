Tailor the CV for this job.

<job>
{{ job | tojson }}
</job>
{% if analysis %}
<job_analysis>
{{ analysis | tojson }}
</job_analysis>
{% endif %}
{% if instructions %}
Extra instructions from the candidate (follow them unless they ask you to invent facts): {{ instructions }}
{% endif %}
{% if previous_draft %}

This is another round. Start from the previous draft below; it may include the candidate's own edits, so keep what they wrote unless the feedback asks otherwise. Change only what the feedback calls for and keep the rest stable.

<previous_draft>
{{ previous_draft | tojson }}
</previous_draft>
{% if earlier_feedback %}
Feedback from earlier rounds (still applies): {{ earlier_feedback | tojson }}
{% endif %}
Feedback for this round: {{ feedback }}

Follow the feedback unless it asks you to add facts that neither the profile nor the candidate notes contain. If it does, keep the text truthful and say in notes what the candidate should add to their profile first.
{% endif %}
{% if candidate_notes %}

<candidate_notes>
{% for note in candidate_notes %}note-{{ loop.index }}: {{ note }}
{% endfor %}</candidate_notes>
The candidate confirmed these notes as true facts about themselves. Treat them as part of the verified profile: you may use their facts (roles, years, clients, work mode, numbers) and cite them as "note-N" in sources. Experience entries still come only from profile ids, so mention a role that exists only in a note in the summary or in a bullet of the closest related role, citing the note. Skills still come only from the profile's skills list.
{% endif %}
