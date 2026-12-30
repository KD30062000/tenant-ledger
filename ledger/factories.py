import factory

from ledger.enums.transactions import EntryKind
from ledger.models import Entry


class EntryFactory(factory.django.DjangoModelFactory):
    """Generate synthetic deposits without client names or personal information."""

    class Meta:
        model = Entry

    firm = factory.Faker("uuid4")
    client_ref = factory.Faker("bothify", text="C-????-########")
    external_id = factory.Faker("uuid4")
    kind = EntryKind.DEPOSIT
    # Deposits range from one cent to one thousand dollars.
    cents = factory.Faker("random_int", min=1, max=100_000)
    effective = factory.Faker("date_between", start_date="-1y", end_date="-1d")
    actor = factory.Faker("uuid4")
