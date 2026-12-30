from django.db import models


class Entry(models.Model):
    # A client is identified by (firm, client_ref). No personal details stored.
    firm = models.CharField(max_length=64)
    client_ref = models.CharField(max_length=64)
    external_id = models.CharField(max_length=64)
    kind = models.CharField(max_length=16)
    cents = models.BigIntegerField()
    effective = models.DateField()
    actor = models.CharField(max_length=64)
    recorded = models.DateTimeField(auto_now_add=True)
    reversal_of = models.OneToOneField(
        "self", null=True, on_delete=models.PROTECT, related_name="reversal"
    )

    class Meta:
        indexes = [models.Index(fields=["firm", "client_ref", "effective"])]
        constraints = [
            models.UniqueConstraint(fields=["firm", "external_id"], name="firm_event"),
            models.CheckConstraint(condition=~models.Q(cents=0), name="nonzero"),
        ]
