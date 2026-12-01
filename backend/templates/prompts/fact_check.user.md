Check this generated text against the profile.

<generated>
{{ items | tojson }}
</generated>
{% if candidate_notes %}

<candidate_notes>
{{ candidate_notes | tojson }}
</candidate_notes>
The candidate confirmed these notes as true facts about themselves. Treat anything they state as supported, exactly like the profile.
{% endif %}
