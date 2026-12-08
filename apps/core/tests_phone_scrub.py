"""Tests for phone_scrub — all 54 original cases ported to Django TestCase.

Import line adjusted from the shared template: `from apps.core.phone_scrub import …`
All test logic is identical to the shared test_phone_scrub.py.
"""

from django.test import TestCase

from apps.core.phone_scrub import (
    foreign_phones,
    national_number,
    rewrite_content,
    scrub_phones,
)

OPL = "797669633"
SOU = "778622334"
ALLOWED = {OPL, SOU}
STUDIOS = (("Opletalova", OPL), ("Soukenická", SOU))
NBSP = " "


def _scrub(text):
    return scrub_phones(text, allowed=ALLOWED, fallback=OPL)


class NationalNumberTests(TestCase):
    def test_national_number_cases(self):
        cases = [
            ("+420 797 669 633", OPL),
            ("00420797669633", OPL),
            ("420797669633", OPL),
            ("797 669 633", OPL),
            ("tel:+420778622334", SOU),
            ("", ""),
            (None, ""),
            ("12345", ""),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(national_number(value), expected)


class ForeignNumberReplacedInSameNotationTests(TestCase):
    def test_foreign_replaced_in_same_notation(self):
        cases = [
            ("+420 607 365 598", "+420 797 669 633"),
            ("+420607365598", "+420797669633"),
            ("00420 607 365 598", "00420 797 669 633"),
            ("607 365 598", "797 669 633"),
            ("607.365.598", "797.669.633"),
            ("607-365-598", "797-669-633"),
            (f"+420{NBSP}607{NBSP}365{NBSP}598", f"+420{NBSP}797{NBSP}669{NBSP}633"),
            ("+420&nbsp;607&nbsp;365&nbsp;598", "+420&nbsp;797&nbsp;669&nbsp;633"),
            ("+420 777 060 456", "+420 797 669 633"),
            ('href="tel:+420607365598"', 'href="tel:+420797669633"'),
            ('href="tel:607365598"', 'href="tel:797669633"'),
            ('href="tel:420607365598"', 'href="tel:420797669633"'),
            (
                'href="https://wa.me/420607365598?text=Dobr%C3%BD"',
                'href="https://wa.me/420797669633?text=Dobr%C3%BD"',
            ),
            (
                "https://api.whatsapp.com/send?phone=420607365598&text=a",
                "https://api.whatsapp.com/send?phone=420797669633&text=a",
            ),
            ('"telephone": "+420607365598"', '"telephone": "+420797669633"'),
            ("Volejte +420 607 365 598.", "Volejte +420 797 669 633."),
            ("(+420 607 365 598)", "(+420 797 669 633)"),
        ]
        for foreign, expected in cases:
            with self.subTest(foreign=foreign):
                self.assertEqual(_scrub(foreign), expected)


class AllowedNumbersKeptTests(TestCase):
    def test_allowed_numbers_are_kept(self):
        cases = [
            "+420 797 669 633",
            "+420 778 622 334",
            'href="tel:+420778622334"',
            "https://wa.me/420797669633?text=x",
            "778 622 334",
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertEqual(_scrub(text), text)


class NonPhonesUntouchedTests(TestCase):
    def test_non_phones_are_untouched(self):
        cases = [
            "https://res.cloudinary.com/x/image/upload/v1712345678/a.jpg",
            "v1420123456789",
            "id=420111222333444",
            "cena 1 420 Kč",
            "1 234 567 890 Kč",
            "14.420607365598",
            "photo-607365598.jpg",
            "607365598",  # nine bare digits outside a phone context: an ID
            '<div id="m607365598">',
            'data-id="607365598"',
            "IČO 12345678, DIČ CZ12345678",
            "2026-12-08 13:05:59",
            "GTM-KSKSGNL8 G-1234567890",
            "",
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertEqual(_scrub(text), text)
                self.assertEqual(foreign_phones(text, ALLOWED), set())


class ScrubReportsReplacementsTests(TestCase):
    def test_scrub_reports_replacements_and_handles_empty(self):
        seen = []
        out = scrub_phones(
            "a +420 607 365 598 b tel:+420777060456",
            allowed=ALLOWED,
            fallback=SOU,
            on_replace=lambda old, new: seen.append((old, new)),
        )
        self.assertEqual(out, "a +420 778 622 334 b tel:+420778622334")
        self.assertEqual(
            seen,
            [("+420 607 365 598", "+420 778 622 334"), ("+420777060456", "+420778622334")],
        )
        self.assertEqual(scrub_phones("", allowed=ALLOWED, fallback=OPL), "")
        self.assertIsNone(scrub_phones(None, allowed=ALLOWED, fallback=OPL))


class ForeignPhonesListsOnlyForeignTests(TestCase):
    def test_foreign_phones_lists_only_foreign(self):
        html = (
            '<a href="tel:+420797669633">+420 797 669 633</a> '
            '<a href="https://wa.me/420607365598">WA</a>'
            " +420 777 060 456 v1712345678"
        )
        self.assertEqual(foreign_phones(html, ALLOWED), {"607365598", "777060456"})
        self.assertEqual(foreign_phones(None, ALLOWED), set())


class RewriteContentTests(TestCase):
    def test_rewrite_tel_link_becomes_one_link_per_studio(self):
        src = '<p>Volejte <a href="tel:+420607365598" class="x">+420 607 365 598</a> kdykoli.</p>'
        self.assertEqual(
            rewrite_content(src, studios=STUDIOS),
            (
                '<p>Volejte <a href="tel:+420797669633" class="x">+420 797 669 633</a> (Opletalova) / '
                '<a href="tel:+420778622334" class="x">+420 778 622 334</a> (Soukenická) kdykoli.</p>'
            ),
        )

    def test_rewrite_whatsapp_link_keeps_text_and_query(self):
        src = '<a rel="noopener" href="https://wa.me/420607365598?text=Dobr%C3%BD%20den">WhatsApp</a>'
        self.assertEqual(
            rewrite_content(src, studios=STUDIOS),
            (
                '<a rel="noopener" href="https://wa.me/420797669633?text=Dobr%C3%BD%20den">WhatsApp</a> (Opletalova) / '
                '<a rel="noopener" href="https://wa.me/420778622334?text=Dobr%C3%BD%20den">WhatsApp</a> (Soukenická)'
            ),
        )

    def test_rewrite_bare_number_names_both_studios(self):
        self.assertEqual(
            rewrite_content("Rezervace na +420 607 365 598.", studios=STUDIOS),
            "Rezervace na +420 797 669 633 (Opletalova) / +420 778 622 334 (Soukenická).",
        )
        self.assertEqual(
            rewrite_content("tel. 607 365 598", studios=STUDIOS),
            "tel. 797 669 633 (Opletalova) / 778 622 334 (Soukenická)",
        )

    def test_rewrite_respects_site_order(self):
        reverse = (("Soukenická", SOU), ("Opletalova", OPL))
        self.assertEqual(
            rewrite_content("+420 607 365 598", studios=reverse),
            "+420 778 622 334 (Soukenická) / +420 797 669 633 (Opletalova)",
        )

    def test_rewrite_other_link_target_falls_back_to_first(self):
        src = '<area href="tel:+420607365598">'
        self.assertEqual(rewrite_content(src, studios=STUDIOS), '<area href="tel:+420797669633">')

    def test_rewrite_is_idempotent_and_leaves_clean_text_alone(self):
        src = (
            '<p><a href="tel:+420607365598">+420 607 365 598</a>, WhatsApp '
            '<a href="https://wa.me/420607365598">zde</a>, nebo 607 365 598.</p>'
        )
        once = rewrite_content(src, studios=STUDIOS)
        self.assertEqual(foreign_phones(once, ALLOWED), set())
        self.assertIs(rewrite_content(once, studios=STUDIOS), once)
        clean = '<a href="tel:+420797669633">+420 797 669 633</a> a v1712345678'
        self.assertIs(rewrite_content(clean, studios=STUDIOS), clean)
        self.assertEqual(rewrite_content("", studios=STUDIOS), "")
        self.assertIsNone(rewrite_content(None, studios=STUDIOS))

    def test_rewrite_link_to_allowed_number_is_not_split(self):
        src = '<a href="tel:+420778622334">Soukenická</a> a jinak +420 607 365 598'
        self.assertEqual(
            rewrite_content(src, studios=STUDIOS),
            (
                '<a href="tel:+420778622334">Soukenická</a> a jinak '
                "+420 797 669 633 (Opletalova) / +420 778 622 334 (Soukenická)"
            ),
        )

    def test_rewrite_two_links_in_one_paragraph_are_split_separately(self):
        src = '<a href="tel:+420607365598">A</a> text <a href="tel:+420777060456">B</a>'
        self.assertEqual(
            rewrite_content(src, studios=STUDIOS),
            (
                '<a href="tel:+420797669633">A</a> (Opletalova) / <a href="tel:+420778622334">A</a> (Soukenická)'
                " text "
                '<a href="tel:+420797669633">B</a> (Opletalova) / <a href="tel:+420778622334">B</a> (Soukenická)'
            ),
        )
