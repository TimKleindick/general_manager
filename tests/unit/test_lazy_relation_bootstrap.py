"""Exercise late ORM registration without touching the application registry."""

from django.db import models
from django.test.utils import isolate_apps

from general_manager import bootstrap


@isolate_apps("tests")
def test_an_early_relation_scan_does_not_break_nested_querysets() -> None:
    class Machine(models.Model):
        site = models.ForeignKey("tests.Site", on_delete=models.CASCADE)
        owners = models.ManyToManyField("Owner")
        stamp = models.OneToOneField("Stamp", on_delete=models.PROTECT)

        class Meta:
            app_label = "tests"

    # Loading one manager can build the relation tree for all managers
    # before the other end of a string relation has been registered.
    Machine._meta.get_fields()
    site = Machine._meta.get_field("site")
    owners = Machine._meta.get_field("owners")
    stamp = Machine._meta.get_field("stamp")
    assert isinstance(site.related_model, str)
    assert isinstance(owners.related_model, str)
    assert isinstance(stamp.related_model, str)

    class Site(models.Model):
        title = models.CharField(max_length=32)

        class Meta:
            app_label = "tests"

    class Owner(models.Model):
        class Meta:
            app_label = "tests"

    class Stamp(models.Model):
        class Meta:
            app_label = "tests"

    all_models = Machine._meta.apps.get_models(include_auto_created=True)
    bootstrap._refresh_resolved_relations(all_models)
    assert site.related_model is Site
    assert owners.related_model is Owner
    assert stamp.related_model is Stamp
    through = owners.remote_field.through
    assert through._meta.get_field("owner").related_model is Owner
    bootstrap._refresh_resolved_relations(all_models)
    assert vars(site)["related_model"] is Site
    ids = Machine.objects.filter(site__title="west").values("pk")
    query = Machine.objects.filter(pk__in=ids).query
    assert "tests_site" in str(query)


@isolate_apps("tests")
def test_pending_and_unread_relations_are_left_alone() -> None:
    class OpenPlan(models.Model):
        target = models.ForeignKey("FutureTarget", on_delete=models.CASCADE)
        uninspected = models.ForeignKey("Unknown", on_delete=models.CASCADE)

        class Meta:
            app_label = "tests"

    relation = OpenPlan._meta.get_field("target")
    untouched = OpenPlan._meta.get_field("uninspected")
    initial = relation.related_model
    assert isinstance(initial, str)
    assert "related_model" not in vars(untouched)
    bootstrap._refresh_resolved_relations([OpenPlan])
    assert vars(relation)["related_model"] is initial
    assert "related_model" not in vars(untouched)
