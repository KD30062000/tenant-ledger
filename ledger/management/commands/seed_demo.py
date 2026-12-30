from django.core.management.base import BaseCommand
from django.db import transaction

from ledger.factories import EntryFactory
from ledger.models import Entry


class Command(BaseCommand):
    help = "Create synthetic local deposits for two demo firms sharing a client reference."

    @transaction.atomic
    def handle(self, **options):
        count = 0
        for firm in ("northbridge", "second-demo"):
            for index in range(10):
                entry = EntryFactory.build(
                    firm=firm, client_ref="DEMO1", external_id=f"seed:{index}",
                    actor="demo-generator",
                )
                if not Entry.objects.filter(firm=firm, external_id=entry.external_id).exists():
                    entry.save()
                    count += 1
        self.stdout.write(f"Created {count} demo deposits for DEMO1")
