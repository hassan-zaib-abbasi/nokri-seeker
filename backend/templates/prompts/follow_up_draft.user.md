Today is {{ today }}. Draft a follow-up for this application (status: {{ status }}{% if applied_at %}, applied {{ applied_at }}{% endif %}).

<job>
{{ job | tojson }}
</job>
Sender name: {{ sender_name }}
Recipient name: {{ recipient_name or "unknown" }}
{% if previous %}
<previous_email sent="{{ previous.sent_at }}">
Subject: {{ previous.subject }}

{{ previous.body }}
</previous_email>
{% endif %}
{% if instructions %}
Extra instructions from the candidate (follow them unless they ask you to invent facts): {{ instructions }}
{% endif %}
