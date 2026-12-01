<cv_text>
{{ cv_text }}
</cv_text>

<ats_report>
{{ report | tojson }}
</ats_report>
{% if job %}
<job>
{{ job | tojson }}
</job>
{% endif %}
