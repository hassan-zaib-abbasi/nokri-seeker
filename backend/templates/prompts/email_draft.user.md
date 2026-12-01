Draft the application email.

<job>
{{ job | tojson }}
</job>
Sender name: {{ sender_name }}
Recipient name: {{ recipient_name or "unknown" }}
Attached documents: {{ attachments | join(", ") if attachments else "none" }}
{% if instructions %}
Extra instructions from the candidate (follow them unless they ask you to invent facts): {{ instructions }}
{% endif %}
