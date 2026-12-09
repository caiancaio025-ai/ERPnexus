from types import SimpleNamespace
import unittest

from app.laboratory.delivery_label import delivery_invoices


class DeliveryInvoiceTest(unittest.TestCase):
    def order(self, **values):
        order = dict.fromkeys(["entry_invoice", "exit_invoice", "entry_invoice_2", "entry_invoice_3",
                               "exit_invoice_2", "exit_invoice_3"])
        for cycle in range(1, 4):
            for kind in ("entry", "exit"):
                order[f"warranty_{kind}_invoice_{cycle}"] = None
        return SimpleNamespace(**(order | values))

    def test_incoming_requires_outgoing(self):
        for outgoing in (None, " ", "SNF", "-"):
            with self.subTest(outgoing=outgoing), self.assertRaises(ValueError):
                delivery_invoices(self.order(entry_invoice="103", exit_invoice=outgoing))
        self.assertEqual(delivery_invoices(self.order(entry_invoice="103", exit_invoice="107")), ("103", "107"))

    def test_snf_exception_requires_explicit_entry(self):
        self.assertEqual(delivery_invoices(self.order(entry_invoice=" snf ")), ("snf", ""))
        with self.assertRaises(ValueError):
            delivery_invoices(self.order())

    def test_real_additional_entry_requires_invoice(self):
        with self.assertRaises(ValueError):
            delivery_invoices(self.order(entry_invoice="SNF", entry_invoice_2="123"))

    def test_warranty_cycle_uses_its_own_documents(self):
        order = self.order(entry_invoice="101", exit_invoice="102", warranty_entry_invoice_2="204")
        with self.assertRaises(ValueError):
            delivery_invoices(order)
        order.warranty_exit_invoice_2 = "205"
        self.assertEqual(delivery_invoices(order), ("204", "205"))
