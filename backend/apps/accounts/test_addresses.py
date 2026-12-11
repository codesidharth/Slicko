import threading
from uuid import uuid4

from django.db import connection
from django.test import TransactionTestCase

from common.api_testing import ApiTestCase

from .addresses import create_address, set_default
from .models import Address, User

PASSWORD = "Tr1cky-Horse-Battery"
LIST = "/api/v1/auth/addresses/"


def payload(**kw):
    data = {"full_name": "Asha Rao", "phone": "9876543210", "line1": "12 MG Road", "city": "Bengaluru",
            "state": "Karnataka", "state_code": "29", "postal_code": "560001"}
    data.update(kw)
    return data


class AddressTestCase(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(email="asha@example.com", password=PASSWORD)
        self.other = User.objects.create_user(email="other@example.com", password=PASSWORD)
        self.auth = self.bearer(self.user)
        self.other_auth = self.bearer(self.other)

    def create(self, auth=None, **kw):
        return self.client.post(LIST, payload(**kw), format="json", **(auth or self.auth))

    def detail(self, address_id, suffix=""):
        return f"{LIST}{address_id}/{suffix}"

    def flags(self):
        """{id: (default_shipping, default_billing)} for the caller's live addresses."""
        r = self.client.get(LIST, **self.auth)
        return {a["id"]: (a["is_default_shipping"], a["is_default_billing"]) for a in r.data}


class AddressCrudTests(AddressTestCase):
    def test_requires_authentication(self):
        self.assertEqual(self.client.get(LIST).status_code, 401)
        self.assertEqual(self.client.post(LIST, payload(), format="json").status_code, 401)

    def test_create_returns_the_address_with_normalized_values(self):
        r = self.create(label="Home", gstin="29abcde1234f1z5", line2="Flat 4")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["phone"], "+919876543210")
        self.assertEqual(r.data["gstin"], "29ABCDE1234F1Z5")
        self.assertEqual(r.data["country_code"], "IN")
        self.assertEqual(r.data["address_type"], "both")
        self.assertEqual(r.data["line2"], "Flat 4")
        self.assertNotIn("user", r.data)
        self.assertEqual(Address.objects.get(public_id=r.data["id"]).user_id, self.user.id)

    def test_get_one_and_patch(self):
        a = self.create().data
        self.assertEqual(self.client.get(self.detail(a["id"]), **self.auth).data["city"], "Bengaluru")
        r = self.client.patch(self.detail(a["id"]), {"city": "Mysuru", "landmark": "Near the temple"}, format="json", **self.auth)
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.data["city"], r.data["landmark"]), ("Mysuru", "Near the temple"))
        self.assertEqual(r.data["full_name"], "Asha Rao")

    def test_put_and_post_on_detail_are_not_allowed(self):
        a = self.create().data
        self.assertEqual(self.client.put(self.detail(a["id"]), payload(), format="json", **self.auth).status_code, 405)
        self.assertEqual(self.client.post(self.detail(a["id"]), {}, format="json", **self.auth).status_code, 405)

    def test_optional_blank_fields_become_null(self):
        r = self.create(label="  ", line2="", landmark="", gstin="", delivery_instructions="")
        self.assertEqual(r.status_code, 201)
        for name in ("label", "line2", "landmark", "gstin", "delivery_instructions"):
            self.assertIsNone(r.data[name], name)

    def test_values_are_stripped(self):
        r = self.create(full_name="  Asha Rao  ", city="  Bengaluru ", line1=" 12 MG Road ")
        self.assertEqual((r.data["full_name"], r.data["city"], r.data["line1"]), ("Asha Rao", "Bengaluru", "12 MG Road"))

    def test_default_flags_cannot_be_set_through_create_or_patch(self):
        first = self.create().data
        second = self.create(is_default_shipping=True, is_default_billing=True).data
        self.assertEqual(self.flags()[second["id"]], (False, False))
        self.client.patch(self.detail(second["id"]), {"is_default_shipping": True}, format="json", **self.auth)
        self.assertEqual(self.flags()[first["id"]], (True, True))

    def test_list_only_returns_my_live_addresses_defaults_first(self):
        a = self.create(label="A").data
        b = self.create(label="B").data
        c = self.create(label="C").data
        self.create(auth=self.other_auth, label="theirs")
        self.client.delete(self.detail(b["id"]), **self.auth)
        r = self.client.get(LIST, **self.auth)
        self.assertEqual([x["label"] for x in r.data], ["A", "C"])  # default (A) first, then newest
        self.assertEqual({x["id"] for x in r.data}, {a["id"], c["id"]})

    def test_delete_is_a_soft_delete(self):
        a = self.create().data
        self.assertEqual(self.client.delete(self.detail(a["id"]), **self.auth).status_code, 204)
        row = Address.objects.get(public_id=a["id"])
        self.assertIsNotNone(row.deleted_at)
        self.assertEqual(self.client.get(self.detail(a["id"]), **self.auth).status_code, 404)
        self.assertEqual(self.client.delete(self.detail(a["id"]), **self.auth).status_code, 404)
        self.assertEqual(self.client.patch(self.detail(a["id"]), {"city": "X"}, format="json", **self.auth).status_code, 404)

    def test_unknown_id_is_404(self):
        self.assertEqual(self.client.get(self.detail(uuid4()), **self.auth).status_code, 404)


class AddressOwnershipTests(AddressTestCase):
    """SRS edge case: unauthorized access to another user's address. Always 404, never 403."""

    def setUp(self):
        super().setUp()
        self.theirs = self.create(auth=self.other_auth, label="theirs").data
        self.url = self.detail(self.theirs["id"])

    def assert_untouched(self):
        row = Address.objects.get(public_id=self.theirs["id"])
        self.assertEqual(row.label, "theirs")
        self.assertIsNone(row.deleted_at)
        self.assertEqual((row.is_default_shipping, row.is_default_billing), (True, True))

    def test_cannot_read_another_users_address(self):
        self.assertEqual(self.client.get(self.url, **self.auth).status_code, 404)
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_cannot_edit_another_users_address(self):
        r = self.client.patch(self.url, {"label": "hacked", "city": "Hacked"}, format="json", **self.auth)
        self.assertEqual(r.status_code, 404)
        self.assert_untouched()

    def test_cannot_delete_another_users_address(self):
        self.assertEqual(self.client.delete(self.url, **self.auth).status_code, 404)
        self.assert_untouched()

    def test_cannot_set_defaults_on_another_users_address(self):
        mine = self.create().data
        for kind in ("shipping", "billing"):
            r = self.client.post(self.detail(self.theirs["id"], f"set-default-{kind}/"), **self.auth)
            self.assertEqual(r.status_code, 404, kind)
        self.assert_untouched()
        self.assertEqual(self.flags()[mine["id"]], (True, True))  # my own defaults were not disturbed

    def test_not_found_looks_identical_for_missing_and_foreign(self):
        foreign = self.client.get(self.url, **self.auth)
        missing = self.client.get(self.detail(uuid4()), **self.auth)
        self.assertEqual((foreign.status_code, foreign.data), (missing.status_code, missing.data))

    def test_a_deleted_address_of_mine_is_404_for_me_too(self):
        mine = self.create().data
        self.client.delete(self.detail(mine["id"]), **self.auth)
        self.assertEqual(self.client.post(self.detail(mine["id"], "set-default-shipping/"), **self.auth).status_code, 404)


class AddressDefaultTests(AddressTestCase):
    def test_first_address_becomes_both_defaults(self):
        a = self.create().data
        self.assertEqual((a["is_default_shipping"], a["is_default_billing"]), (True, True))

    def test_first_address_respects_its_type(self):
        a = self.create(address_type="shipping").data
        self.assertEqual((a["is_default_shipping"], a["is_default_billing"]), (True, False))
        b = self.create(address_type="billing").data  # first billing-eligible address becomes the billing default
        self.assertEqual((b["is_default_shipping"], b["is_default_billing"]), (False, True))
        self.assertEqual(self.flags()[a["id"]], (True, False))

    def test_second_address_does_not_steal_the_default(self):
        a = self.create().data
        b = self.create().data
        self.assertEqual(self.flags(), {a["id"]: (True, True), b["id"]: (False, False)})

    def test_set_default_shipping_switches_only_shipping(self):
        a = self.create().data
        b = self.create().data
        r = self.client.post(self.detail(b["id"], "set-default-shipping/"), **self.auth)
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.data["is_default_shipping"], r.data["is_default_billing"]), (True, False))
        self.assertEqual(self.flags(), {a["id"]: (False, True), b["id"]: (True, False)})

    def test_set_default_billing_switches_only_billing(self):
        a = self.create().data
        b = self.create().data
        self.assertEqual(self.client.post(self.detail(b["id"], "set-default-billing/"), **self.auth).status_code, 200)
        self.assertEqual(self.flags(), {a["id"]: (True, False), b["id"]: (False, True)})

    def test_setting_the_current_default_again_is_fine(self):
        a = self.create().data
        self.assertEqual(self.client.post(self.detail(a["id"], "set-default-shipping/"), **self.auth).status_code, 200)
        self.assertEqual(self.flags(), {a["id"]: (True, True)})

    def test_defaults_require_a_matching_address_type(self):
        a = self.create().data
        b = self.create(address_type="billing").data
        c = self.create(address_type="shipping").data
        r = self.client.post(self.detail(b["id"], "set-default-shipping/"), **self.auth)
        self.assertEqual(r.status_code, 400)
        self.assertIn("address_type", r.data)
        self.assertEqual(self.client.post(self.detail(c["id"], "set-default-billing/"), **self.auth).status_code, 400)
        self.assertEqual(self.client.post(self.detail(b["id"], "set-default-billing/"), **self.auth).status_code, 200)
        self.assertEqual(self.client.post(self.detail(c["id"], "set-default-shipping/"), **self.auth).status_code, 200)
        self.assertEqual(self.flags(), {a["id"]: (False, False), b["id"]: (False, True), c["id"]: (True, False)})

    def test_deleting_a_default_promotes_the_most_recent_eligible_address(self):
        a = self.create().data
        b = self.create().data
        c = self.create().data
        self.client.delete(self.detail(a["id"]), **self.auth)
        self.assertEqual(self.flags(), {b["id"]: (False, False), c["id"]: (True, True)})

    def test_promotion_skips_ineligible_addresses(self):
        a = self.create().data
        billing_only = self.create(address_type="billing").data
        shipping_only = self.create(address_type="shipping").data
        self.client.delete(self.detail(a["id"]), **self.auth)
        self.assertEqual(self.flags(), {billing_only["id"]: (False, True), shipping_only["id"]: (True, False)})

    def test_deleting_the_last_address_leaves_no_defaults_and_a_new_one_gets_them(self):
        a = self.create().data
        self.client.delete(self.detail(a["id"]), **self.auth)
        self.assertEqual(self.flags(), {})
        b = self.create().data
        self.assertEqual((b["is_default_shipping"], b["is_default_billing"]), (True, True))

    def test_deleting_a_non_default_changes_nothing(self):
        a = self.create().data
        b = self.create().data
        self.client.delete(self.detail(b["id"]), **self.auth)
        self.assertEqual(self.flags(), {a["id"]: (True, True)})

    def test_changing_type_so_a_default_is_invalid_reassigns_it(self):
        a = self.create().data
        b = self.create().data
        r = self.client.patch(self.detail(a["id"]), {"address_type": "billing"}, format="json", **self.auth)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["is_default_shipping"], False)
        self.assertEqual(self.flags(), {a["id"]: (False, True), b["id"]: (True, False)})

    def test_changing_type_clears_the_default_when_nobody_else_is_eligible(self):
        a = self.create().data
        r = self.client.patch(self.detail(a["id"]), {"address_type": "billing"}, format="json", **self.auth)
        self.assertEqual((r.data["is_default_shipping"], r.data["is_default_billing"]), (False, True))
        r = self.client.patch(self.detail(a["id"]), {"address_type": "shipping"}, format="json", **self.auth)
        self.assertEqual((r.data["is_default_shipping"], r.data["is_default_billing"]), (True, False))

    def test_changing_type_makes_a_default_when_none_exists(self):
        a = self.create(address_type="billing").data  # default billing only; no shipping default
        r = self.client.patch(self.detail(a["id"]), {"address_type": "both"}, format="json", **self.auth)
        self.assertEqual((r.data["is_default_shipping"], r.data["is_default_billing"]), (True, True))

    def test_defaults_are_per_user(self):
        mine = self.create().data
        theirs = self.create(auth=self.other_auth).data
        self.assertEqual((mine["is_default_shipping"], theirs["is_default_shipping"]), (True, True))

    def test_at_most_one_default_of_each_kind_after_many_operations(self):
        ids = [self.create(address_type=t).data["id"] for t in ("both", "shipping", "billing", "both", "both")]
        for i, address_id in enumerate(ids):
            for kind in ("shipping", "billing"):
                self.client.post(self.detail(address_id, f"set-default-{kind}/"), **self.auth)
            if i % 2:
                self.client.delete(self.detail(address_id), **self.auth)
            flags = list(self.flags().values())
            self.assertLessEqual(sum(f[0] for f in flags), 1)
            self.assertLessEqual(sum(f[1] for f in flags), 1)


class AddressValidationTests(AddressTestCase):
    def assert_invalid(self, field, **kw):
        r = self.create(**kw)
        self.assertEqual(r.status_code, 400, kw)
        self.assertIn(field, r.data, r.data)
        self.assertEqual(Address.objects.count(), 0)
        return r

    def test_required_fields(self):
        r = self.client.post(LIST, {}, format="json", **self.auth)
        self.assertEqual(r.status_code, 400)
        for field in ("full_name", "phone", "line1", "city", "state", "state_code", "postal_code"):
            self.assertIn(field, r.data)
        self.assertNotIn("address_type", r.data)
        self.assertNotIn("gstin", r.data)

    def test_blank_required_fields_are_rejected(self):
        for field in ("full_name", "line1", "city", "state"):
            self.assert_invalid(field, **{field: "   "})

    def test_phone_formats(self):
        for value, expected in [("9876543210", "+919876543210"), ("6000000000", "+916000000000"),
                                ("+919876543210", "+919876543210"), ("+14155552671", "+14155552671"),
                                (" 98765 43210 ", "+919876543210"), ("+91 98765-43210", "+919876543210")]:
            r = self.create(phone=value)
            self.assertEqual(r.status_code, 201, value)
            self.assertEqual(r.data["phone"], expected, value)
            Address.objects.all().delete()

    def test_invalid_phones(self):
        for value in ("5876543210", "987654321", "98765432100", "abcdefghij", "+0123456789", "+91", "09876543210",
                      "+1234567890123456", ""):
            self.assert_invalid("phone", phone=value)

    def test_postal_code_rules(self):
        for value in ("560001", "110001", "999999"):
            self.assertEqual(self.create(postal_code=value).status_code, 201, value)
        Address.objects.all().delete()
        for value in ("012345", "56001", "5600011", "56000a", "ABCDEF"):
            self.assert_invalid("postal_code", postal_code=value)

    def test_state_code_rules(self):
        for value in ("01", "29", "38", "97", "99"):
            self.assertEqual(self.create(state_code=value).status_code, 201, value)
            Address.objects.all().delete()
        for value in ("00", "39", "40", "96", "98", "9", "290", "ab", ""):
            self.assert_invalid("state_code", state_code=value)

    def test_gstin_rules(self):
        self.assertEqual(self.create(gstin="29ABCDE1234F1Z5").status_code, 201)
        Address.objects.all().delete()
        for value in ("29ABCDE1234F1Z", "29ABCDE1234F1Z55", "29ABCDE1234F1X5", "29ABCDE12345F1Z5", "ABCDE1234F1Z529",
                      "29ABCDE1234F0Z5", "29abcde-234f1z5"):
            self.assert_invalid("gstin", gstin=value)

    def test_gstin_must_start_with_the_state_code(self):
        r = self.assert_invalid("gstin", gstin="27ABCDE1234F1Z5", state_code="29")
        self.assertIn("29", r.data["gstin"][0])
        self.assertEqual(self.create(gstin="27ABCDE1234F1Z5", state_code="27", state="Maharashtra").status_code, 201)

    def test_gstin_check_also_runs_on_patch(self):
        a = self.create(gstin="29ABCDE1234F1Z5").data
        r = self.client.patch(self.detail(a["id"]), {"state_code": "27"}, format="json", **self.auth)
        self.assertEqual(r.status_code, 400)
        self.assertIn("state_code", r.data)
        r = self.client.patch(self.detail(a["id"]), {"gstin": "27ABCDE1234F1Z5"}, format="json", **self.auth)
        self.assertEqual(r.status_code, 400)
        self.assertIn("gstin", r.data)
        r = self.client.patch(self.detail(a["id"]), {"state_code": "27", "state": "Maharashtra", "gstin": None}, format="json", **self.auth)
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.data["gstin"])

    def test_address_type_and_country(self):
        self.assert_invalid("address_type", address_type="home")
        self.assert_invalid("country_code", country_code="US")
        self.assertEqual(self.create(country_code="IN").status_code, 201)

    def test_length_limits(self):
        for field, limit in {"full_name": 150, "line1": 255, "line2": 255, "landmark": 255, "city": 100, "state": 100,
                             "label": 50, "delivery_instructions": 500}.items():
            self.assertEqual(self.create(**{field: "x" * limit}).status_code, 201, field)
            Address.objects.all().delete()
            self.assert_invalid(field, **{field: "x" * (limit + 1)})

    def test_patch_validates_too(self):
        a = self.create().data
        for body in ({"postal_code": "012345"}, {"phone": "123"}, {"state_code": "00"}, {"full_name": ""}):
            r = self.client.patch(self.detail(a["id"]), body, format="json", **self.auth)
            self.assertEqual(r.status_code, 400, body)
        self.assertEqual(Address.objects.get(public_id=a["id"]).postal_code, "560001")


class AddressConcurrencyTests(TransactionTestCase):
    """Real threads, real transactions: the partial unique indexes must never raise."""

    def setUp(self):
        self.user = User.objects.create_user(email="c@example.com", password=PASSWORD)

    def run_threads(self, targets):
        errors = []

        def wrap(fn):
            def runner():
                try:
                    fn()
                except Exception as exc:  # noqa: BLE001
                    errors.append(exc)
                finally:
                    connection.close()
            return runner

        threads = [threading.Thread(target=wrap(fn)) for fn in targets]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        return errors

    def base(self, **kw):
        data = dict(full_name="A", phone="+919876543210", line1="x", city="c", state="Karnataka", state_code="29", postal_code="560001")
        data.update(kw)
        return data

    def test_parallel_first_addresses_leave_exactly_one_default_each(self):
        errors = self.run_threads([lambda: create_address(self.user, self.base()) for _ in range(8)])
        self.assertEqual(errors, [])
        live = Address.objects.filter(user=self.user, deleted_at__isnull=True)
        self.assertEqual(live.count(), 8)
        self.assertEqual(live.filter(is_default_shipping=True).count(), 1)
        self.assertEqual(live.filter(is_default_billing=True).count(), 1)

    def test_parallel_default_switches_leave_exactly_one_default(self):
        addresses = [create_address(self.user, self.base()) for _ in range(6)]
        targets = []
        for address in addresses:
            targets.append(lambda a=address: set_default(a, "shipping"))
            targets.append(lambda a=address: set_default(a, "billing"))
        errors = self.run_threads(targets)
        self.assertEqual(errors, [])
        live = Address.objects.filter(user=self.user, deleted_at__isnull=True)
        self.assertEqual(live.filter(is_default_shipping=True).count(), 1)
        self.assertEqual(live.filter(is_default_billing=True).count(), 1)
