# Copyright 2023 Dixmit
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import base64
import hashlib
from io import BytesIO
from unittest.mock import patch

from lxml import html

from odoo.tests import Form
from odoo.tools.pdf import PdfReader, PdfWriter

from odoo.addons.base.tests.common import BaseCommon

from .common import SignOcaCommon


class TestSign(SignOcaCommon, BaseCommon):
    _test_user_groups = (
        "sign_oca.sign_oca_group_admin",
        "mail.group_mail_template_editor",
        "base.group_partner_manager",
    )

    def test_completed_email_document_and_recipient(self):
        self.request.company_id.sudo().sign_oca_send_sign_request_copy = True
        self.request.write(
            {
                "state": "2_signed",
                "name": "Agreement <Client>",
                "filename": "agreement.pdf",
            }
        )
        original_pdf = self.request.data.content
        with patch.object(type(self.env["mail.thread"]), "message_notify") as notify:
            self.request.action_send_signed_request()
        notify.assert_called_once()
        values = notify.call_args.kwargs
        self.assertEqual(values["partner_ids"], self.signer.ids)
        self.assertEqual(values["subject"], "Fully signed: Agreement <Client>")
        self.assertIn("Agreement &lt;Client&gt;", values["body"])
        self.assertIn("All parties have signed", values["body"])
        self.assertIn("View signed PDF", values["body"])
        signer = self.request.signer_ids
        self.assertIn(
            f"/sign_oca/content/{signer.id}/{signer.access_token}", values["body"]
        )
        self.assertFalse(values["email_add_signature"])
        self.assertEqual(
            values["email_layout_xmlid"], "sign_oca.mail_notification_completion"
        )
        attachments = self.env["ir.attachment"].browse(values["attachment_ids"])
        self.assertEqual(len(attachments), 1)
        self.assertEqual(attachments.name, "agreement - signed.pdf")
        self.assertEqual(self.request.data.content, original_pdf)

    def test_completed_email_button_survives_mail_sanitization(self):
        self.request.company_id.sudo().sign_oca_send_sign_request_copy = True
        self.signer.email = "signer@example.test"
        self.request.write({"state": "2_signed", "filename": "agreement.pdf"})
        self.request.with_context(
            mail_notify_force_send=False
        ).action_send_signed_request()
        mail = (
            self.env["mail.mail"]
            .sudo()
            .search(
                [("recipient_ids", "in", self.signer.ids)], order="id desc", limit=1
            )
        )
        self.assertTrue(mail)
        self.assertEqual(mail.state, "outgoing")
        link = html.fromstring(mail.body_html).xpath(
            '//a[contains(@href, "/sign_oca/content/")]'
        )[0]
        style = link.get("style", "").replace(" ", "").lower()
        self.assertIn("background-color:#173b4a", style)
        self.assertIn("color:#ffffff", style)
        self.assertEqual(link.text_content(), "View signed PDF")

    def test_completed_email_only_for_enabled_completed_requests(self):
        with patch.object(type(self.env["mail.thread"]), "message_notify") as notify:
            self.request.company_id.sudo().sign_oca_send_sign_request_copy = True
            self.request.action_send_signed_request()
            self.request.write({"state": "2_signed"})
            self.request.company_id.sudo().sign_oca_send_sign_request_copy = False
            self.request.action_send_signed_request()
        notify.assert_not_called()

    def test_entered_text_is_literal(self):
        box = PdfReader(BytesIO(self.request.data.content)).pages[0].mediabox
        value = "<b>Synthetic & name</b>"
        page = self.request.signer_ids._get_pdf_page_text(
            {
                "value": value,
                "width": 80,
                "height": 20,
                "position_x": 10,
                "position_y": 10,
            },
            box,
        )
        self.assertIn(value, page.extract_text())

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.template = cls.env["sign.oca.template"].create(
            {
                "data": cls.data,
                "name": "Demo template",
                "filename": "empty.pdf",
            }
        )
        cls.signer = cls.env["res.partner"].create({"name": "Signer"})
        cls.request = cls.env["sign.oca.request"].create(
            {
                "data": cls.data,
                "name": "Demo template",
                "signer_ids": [
                    (
                        0,
                        0,
                        {
                            "partner_id": cls.signer.id,
                            "role_id": cls.role_customer.id,
                        },
                    )
                ],
            }
        )

    def configure_template(self):
        self.template.add_item(
            {
                "field_id": self.env.ref("sign_oca.sign_field_name").id,
                "page": 1,
                "position_x": 10,
                "position_y": 10,
                "width": 10,
                "height": 10,
                "required": True,
            }
        )

    def configure_request(self):
        return self.request.add_item(
            {
                "field_id": self.env.ref("sign_oca.sign_field_name").id,
                "role_id": self.role_customer.id,
                "page": 1,
                "position_x": 10,
                "position_y": 10,
                "width": 10,
                "height": 10,
                "required": True,
            }
        )

    def test_template_configuration(self):
        self.assertFalse(self.template.get_info()["items"])
        self.configure_template()
        self.assertTrue(self.template.get_info()["items"])

    def test_template_field_edition(self):
        self.configure_template()
        self.assertEqual(self.template.item_ids.role_id, self.role_customer)
        self.template.set_item_data(
            self.template.item_ids.id,
            {"role_id": self.env.ref("sign_oca.sign_role_employee").id},
        )
        self.assertEqual(
            self.template.item_ids.role_id, self.env.ref("sign_oca.sign_role_employee")
        )

    def test_template_field_delete(self):
        self.configure_template()
        self.assertTrue(self.template.item_ids)
        self.template.delete_item(self.template.item_ids.id)
        self.assertFalse(self.template.item_ids)

    def test_request_configuration(self):
        self.assertFalse(self.request.get_info()["items"])
        self.configure_request()
        self.assertTrue(self.request.get_info()["items"])
        signer_info = self.request.signer_ids.get_info()
        self.assertEqual(signer_info["partner"]["id"], self.signer.id)
        self.assertEqual(signer_info["partner"]["name"], "Signer")

    def test_request_field_edition(self):
        item = self.configure_request()
        self.assertEqual(
            self.request.get_info()["items"][str(item["id"])]["role_id"],
            self.env.ref("sign_oca.sign_role_customer").id,
        )
        self.request.set_item_data(
            str(item["id"]), {"role_id": self.env.ref("sign_oca.sign_role_employee").id}
        )
        self.assertEqual(
            self.request.get_info()["items"][str(item["id"])]["role_id"],
            self.env.ref("sign_oca.sign_role_employee").id,
        )

    def test_request_field_delete(self):
        item = self.configure_request()
        self.assertTrue(self.request.get_info()["items"])
        self.request.delete_item(str(item["id"]))
        self.assertFalse(self.request.get_info()["items"])

    def test_template_generate_without_model_partner_selection_policy_empty(self):
        """Template without model, role with empty partner type option."""
        self.configure_template()
        f = Form(
            self.env["sign.oca.template.generate"].with_context(
                default_template_id=self.template.id
            )
        )
        with f.signer_ids.edit(0) as signer:
            self.assertFalse(signer.partner_id)
            signer.partner_id = self.partner
        action = f.save().generate()
        request = self.env[action["res_model"]].browse(action["res_id"])
        self.assertEqual(len(request.signer_ids), 1)
        self.assertIn(self.partner, request.signer_ids.mapped("partner_id"))

    def test_template_generate_without_model_partner_selection_policy_default(self):
        """Template without model, role with default partner type option."""
        self.configure_template()
        self.template.item_ids.role_id = self.role_supervisor
        f = Form(
            self.env["sign.oca.template.generate"].with_context(
                default_template_id=self.template.id
            )
        )
        action = f.save().generate()
        request = self.env[action["res_model"]].browse(action["res_id"])
        self.assertEqual(len(request.signer_ids), 1)
        self.assertIn(self.partner, request.signer_ids.mapped("partner_id"))

    def test_sign_request_role_with_default(self):
        request_form = Form(self.env["sign.oca.request"])
        with request_form.signer_ids.new() as signer:
            signer.role_id = self.role_supervisor
            self.assertEqual(signer.partner_id, self.partner)

    def test_sign_request_role_with_expression(self):
        request_form = Form(self.env["sign.oca.request"])
        request_form.record_ref = f"{self.partner_child._name},{self.partner_child.id}"
        with request_form.signer_ids.new() as signer:
            signer.role_id = self.role_child_partner
            self.assertEqual(signer.partner_id, self.partner)

    def test_template_generate_multi_partner(self):
        self.configure_template()
        model_res_partner = self.env.ref("base.model_res_partner")
        self.template.model_id = model_res_partner
        self.template.item_ids.role_id = self.role_child_partner
        partner_child_2 = self.env["res.partner"].create(
            {"name": "Child partner extra", "parent_id": self.partner.id}
        )
        wizard_form = Form(
            self.env["sign.oca.template.generate.multi"].with_context(
                default_model="res.partner", active_ids=self.partner.child_ids.ids
            )
        )
        wizard_form.template_id = self.template
        action = wizard_form.save().generate()
        requests = self.env[action["res_model"]].search(action["domain"])
        self.assertEqual(len(requests), 2)
        signer_partners = requests.mapped("signer_ids.partner_id")
        self.assertIn(self.partner, signer_partners)
        self.assertNotIn(self.partner_child, signer_partners)
        self.assertNotIn(partner_child_2, signer_partners)

    def test_auto_sign_template(self):
        self.configure_template()
        self.assertEqual(0, self.template.request_count)
        f = Form(
            self.env["sign.oca.template.generate"].with_context(
                default_template_id=self.template.id, default_sign_now=True
            )
        )
        f.save().generate()
        self.assertEqual(1, self.template.request_count)
        self.assertEqual(1, self.template.request_ids.signer_count)
        signer = self.template.request_ids.signer_id
        self.assertEqual(self.env.user.partner_id, signer.partner_id)
        self.assertTrue(signer.get_info()["items"])
        data = {}
        for key in signer.get_info()["items"]:
            val = signer.get_info()["items"][key].copy()
            val["value"] = "My Name"
            data[key] = val
        res = signer.action_sign(data)
        self.assertEqual(signer.request_id.state, "2_signed")
        self.assertEqual(res["type"], "ir.actions.act_url")
        self.assertEqual(res["url"], signer.access_url)

    def test_sign_date_field(self):
        """Signing a request with a date item must generate the final PDF.

        Regression test for the report validation failure: _get_pdf_page
        dispatches on field_type, so the date type needs its own renderer.
        """
        self.template.add_item(
            {
                "field_id": self.env.ref("sign_oca.sign_field_date").id,
                "page": 1,
                "position_x": 10,
                "position_y": 30,
                "width": 20,
                "height": 10,
                "required": True,
            }
        )
        f = Form(
            self.env["sign.oca.template.generate"].with_context(
                default_template_id=self.template.id, default_sign_now=True
            )
        )
        f.save().generate()
        signer = self.template.request_ids.signer_id
        data = {}
        for key, item in signer.get_info()["items"].items():
            val = item.copy()
            val["value"] = "08/12/2026"
            data[key] = val
        signer.action_sign(data)
        self.assertEqual(signer.request_id.state, "2_signed")
        self.assertTrue(signer.request_id.data)

    def test_auto_sign_template_cancel(self):
        self.configure_template()
        self.assertEqual(0, self.template.request_count)
        f = Form(
            self.env["sign.oca.template.generate"].with_context(
                default_template_id=self.template.id, default_sign_now=True
            )
        )
        f.save().generate()
        signer = self.template.request_ids.signer_id
        signer.request_id.cancel()
        self.assertEqual(signer.request_id.state, "3_cancel")

    def test_inalterability(self):
        self.configure_template()
        f = Form(
            self.env["sign.oca.template.generate"].with_context(
                default_template_id=self.template.id, default_sign_now=True
            )
        )
        f.save().generate()
        signer = self.template.request_ids.signer_id
        data = {}
        for key in signer.get_info()["items"]:
            val = signer.get_info()["items"][key].copy()
            val["value"] = "My Name"
            data[key] = val
        signer.action_sign(data)
        self.assertFalse(signer.altered_hash)
        f = Form(
            self.env["sign.oca.template.generate"].with_context(
                default_template_id=self.template.id, default_sign_now=True
            )
        )
        f.save().generate()
        signer_2 = self.template.request_ids.signer_id.filtered(lambda r: r != signer)
        data = {}
        for key in signer_2.get_info()["items"]:
            val = signer_2.get_info()["items"][key].copy()
            val["value"] = "My Name"
            data[key] = val
        signer_2.action_sign(data)
        self.assertFalse(signer_2.altered_hash)
        signer.signature_hash = signer.signature_hash + "AA"
        self.assertTrue(signer.altered_hash)
        signer_2.invalidate_recordset()
        self.assertFalse(signer_2.altered_hash)
        signer.inalterable_hash = signer._get_new_hash(signer.secure_sequence_number)
        signer_2.invalidate_recordset()
        self.assertTrue(signer_2.altered_hash)

    def test_sign_multi_page_twice(self):
        """Each signer draws on their own page and keeps every other page."""
        writer = PdfWriter()
        for _index in range(3):
            # A new reader each time, so the pages do not share their content
            source = PdfReader(BytesIO(base64.b64decode(self.data)))
            writer.add_page(source.pages[0])
        stream = BytesIO()
        writer.write(stream)
        request = self.env["sign.oca.request"].create(
            {
                "data": base64.b64encode(stream.getvalue()).decode("ascii"),
                "name": "Three pages",
                "signer_ids": [
                    (0, 0, {"partner_id": partner.id, "role_id": role.id})
                    for partner, role in (
                        (self.signer, self.role_customer),
                        (self.partner, self.role_supervisor),
                    )
                ],
            }
        )
        for page, role in ((1, self.role_customer), (3, self.role_supervisor)):
            request.add_item(
                {
                    "field_id": self.env.ref("sign_oca.sign_field_name").id,
                    "role_id": role.id,
                    "page": page,
                    "position_x": 10,
                    "position_y": 10,
                    "width": 40,
                    "height": 10,
                    "required": True,
                }
            )
        request.action_send()
        names = {self.role_customer: "First Name", self.role_supervisor: "Second Name"}
        for signer in request.signer_ids:
            items = signer.get_info()["items"]
            for item in items.values():
                if item["role_id"] == signer.role_id.id:
                    item["value"] = names[signer.role_id]
            signer.action_sign(items)
            content = request.data.content
            self.assertEqual(signer.signature_hash, hashlib.sha1(content).hexdigest())
            self.assertEqual(request.current_hash, signer.signature_hash)
        texts = [page.extract_text() for page in PdfReader(BytesIO(content)).pages]
        self.assertEqual(len(texts), 3)
        self.assertIn("First Name", texts[0])
        self.assertNotIn("Second Name", texts[0])
        self.assertNotIn("Name", texts[1])
        self.assertIn("Second Name", texts[2])
        self.assertNotIn("First Name", texts[2])
        self.assertEqual(request.state, "2_signed")
