import os
import re
from html import unescape
from pathlib import Path

from django.test import TestCase
from django.utils.html import strip_tags

from apps.core.management.commands.seed_site import _rewrite_retired_service_links
from apps.core.models import SiteSettings
from apps.core.phone_constants import (
    ALLOWED_NATIONALS,
    ALLOWED_NUMBERS,
    FORBIDDEN_NUMBERS,
    PHONE_A_DISPLAY, PHONE_A_WA_DIGITS,
)
from apps.core.phone_scrub import foreign_phones
from apps.core.seed_data_services import SERVICES
from apps.services.models import Service

_REPO_ROOT = Path(__file__).resolve().parents[2]


class PublicCompanyDetailsTests(TestCase):
    def test_site_settings_defaults_use_studio_phones(self):
        """SiteSettings defaults should use the Opletalova phone number, not any forbidden number."""
        site = SiteSettings.load()

        self.assertEqual(site.address, 'Opletalova 1566/30, 110 00 Praha')
        # phone_primary must be the Opletalova number
        self.assertEqual(site.phone_primary, PHONE_A_DISPLAY)
        self.assertNotEqual(site.phone_primary, '+420 607 365 598')
        self.assertNotEqual(site.whatsapp_number, '420607365598')

    def test_homepage_has_requested_seo_and_legal_disclaimer(self):
        response = self.client.get('/cs/')

        self.assertContains(response, '<title>Black Diamond Spa | Luxusní relaxační masáže Praha</title>', html=True)
        self.assertContains(response, 'Prémiový masážní salon v centru Prahy na adrese Opletalova 30.')
        self.assertContains(response, 'Provozovatelem salonu Black Diamond Spa je společnost Prague relax s.r.o.')
        self.assertContains(response, 'Black Diamond Spa je registrovaná ochranná známka.')

        english = self.client.get('/en/')
        russian = self.client.get('/ru/')
        self.assertContains(
            english,
            '<title>Black Diamond Spa | Luxury Relaxation Massages Prague</title>',
            html=True,
        )
        self.assertContains(
            english,
            'Premium massage salon in central Prague at Opletalova 30.',
        )
        self.assertContains(
            russian,
            '<title>Black Diamond Spa | Роскошный расслабляющий массаж в Праге</title>',
            html=True,
        )
        self.assertContains(
            russian,
            'Премиальный массажный салон в центре Праги по адресу Opletalova 30.',
        )
        self.assertContains(english, 'The operator of Black Diamond Spa is Prague relax s.r.o.')
        self.assertContains(english, 'All our services are provided by certified staff')
        self.assertContains(russian, 'Оператором салона Black Diamond Spa является компания Prague relax s.r.o.')
        self.assertContains(russian, 'Все наши услуги предоставляются сертифицированным персоналом')

    def test_contact_and_privacy_show_legal_operator(self):
        contact = self.client.get('/cs/kontakty/')
        privacy = self.client.get('/cs/soukromi/')

        for response in (contact, privacy):
            self.assertContains(response, 'Prague relax s.r.o.')
            self.assertContains(response, '23481412')
            self.assertContains(response, 'Chvalská 718/10, Hloubětín, 198 00 Praha 9')
        self.assertContains(contact, 'Opletalova 1566/30')
        self.assertContains(contact, '+420 776 599 705')
        # 778 must NOT appear on the contact page
        self.assertNotContains(contact, '778 622 334')
        self.assertNotContains(contact, '778622334')

    def test_seed_has_requested_localized_service_summaries(self):
        by_slug = {service['slug']: service for service in SERVICES}

        self.assertEqual(
            by_slug['vip-masaz']['short_cs'],
            'Exkluzivní a individuální celotělová péče s plnou pozorností certifikovaného terapeuta za využití prémiových bio olejů.',
        )
        self.assertIn('certified therapist', by_slug['vip-masaz']['short_en'])
        self.assertIn('сертифицированного терапевта', by_slug['vip-masaz']['short_ru'])
        self.assertEqual(
            by_slug['masaz-pro-zeny']['short_cs'],
            'Zklidňující regenerační rituál v harmonickém a plně soukromém prostředí, zaměřený na odbourání stresu a hluboké uvolnění svalů.',
        )

    def test_service_details_render_requested_summary_as_primary_copy(self):
        service_fields = {field.name for field in Service._meta.fields}
        expected_services = {
            item['slug']: item
            for item in SERVICES
            if item['slug'] in ('vip-masaz', 'masaz-pro-zeny')
        }
        for item in expected_services.values():
            Service.objects.create(**{
                key: value
                for key, value in item.items()
                if key in service_fields and key != 'id'
            })

        for language in ('cs', 'en', 'ru'):
            for slug, item in expected_services.items():
                response = self.client.get(f'/{language}/masaze/{slug}/')
                self.assertEqual(response.status_code, 200)
                match = re.search(
                    r'<p class="service-detail__lead"[^>]*>(.*?)</p>',
                    response.content.decode(),
                    flags=re.S,
                )
                self.assertIsNotNone(match)
                self.assertEqual(
                    ' '.join(strip_tags(match.group(1)).split()),
                    item[f'short_{language}'],
                )
                rendered_text = ' '.join(
                    strip_tags(unescape(response.content.decode())).split()
                )
                self.assertIn(item[f'description_{language}'], rendered_text)


class PublicRoutingAndSeoTests(TestCase):
    def test_therapist_detail_redirect_ignores_slug_in_every_language(self):
        for language in ('cs', 'en', 'ru'):
            response = self.client.get(f'/{language}/masazistky/julia/')
            self.assertRedirects(
                response,
                f'/{language}/',
                fetch_redirect_response=False,
            )

    def test_retired_services_redirect_to_active_service_in_every_language(self):
        retired_slugs = (
            'aromaterapie',
            'cbd-relaxacni-masaz',
            'klasicka-masaz',
            'lymfaticka-masaz',
        )
        for language in ('cs', 'en', 'ru'):
            for retired_slug in retired_slugs:
                response = self.client.get(
                    f'/{language}/masaze/{retired_slug}/'
                )
                self.assertRedirects(
                    response,
                    f'/{language}/masaze/relaxacni-masaz/',
                    status_code=301,
                    fetch_redirect_response=False,
                )

    def test_seed_rewrites_retired_service_links(self):
        content = (
            '<a href="/cs/masaze/aromaterapie/">Aroma</a>'
            '<a href="/en/masaze/lymfaticka-masaz/">Lymphatic</a>'
        )
        rewritten = _rewrite_retired_service_links(content)
        self.assertNotIn('/masaze/aromaterapie/', rewritten)
        self.assertNotIn('/masaze/lymfaticka-masaz/', rewritten)
        self.assertEqual(rewritten.count('/masaze/relaxacni-masaz/'), 2)

    def test_robots_and_sitemap_are_public_and_multilingual(self):
        robots = self.client.get('/robots.txt')
        self.assertEqual(robots.status_code, 200)
        self.assertEqual(robots['Content-Type'], 'text/plain; charset=utf-8')
        self.assertContains(
            robots,
            'Sitemap: https://black-diamond.cz/sitemap.xml',
        )

        sitemap_response = self.client.get('/sitemap.xml')
        self.assertEqual(sitemap_response.status_code, 200)
        self.assertIn('application/xml', sitemap_response['Content-Type'])
        sitemap_xml = sitemap_response.content.decode()
        for language in ('cs', 'en', 'ru'):
            self.assertIn(f'https://testserver/{language}/', sitemap_xml)
        self.assertNotIn('aromaterapie', sitemap_xml)

    def test_canonical_and_hreflang_use_the_live_domain_in_every_language(self):
        for language in ('cs', 'en', 'ru'):
            response = self.client.get(f'/{language}/')
            self.assertEqual(response.status_code, 200)
            self.assertContains(
                response,
                f'<link rel="canonical" href="https://black-diamond.cz/{language}/">',
                html=True,
            )
            self.assertNotContains(response, 'https://blackdiamond.cz')

        contact = self.client.get('/en/kontakty/')
        self.assertContains(
            contact,
            '<link rel="alternate" hreflang="x-default" href="https://black-diamond.cz/cs/kontakty/">',
            html=True,
        )


class PhoneLockdownGuardTests(TestCase):
    """Guard: fail if any forbidden or non-Opletalova phone number appears.

    Owner's decision 2026-12-12: exactly ONE number allowed anywhere on site:
    +420 776 599 705 (Opletalova).
    +420 778 622 334 (Soukenická), +420 607 365 598, +420 777 060 456 are FORBIDDEN.
    """

    # Pattern catches Czech mobiles in any format (compact digits or spaced display).
    _PHONE_RE = re.compile(
        r'(?:420|(?:\+420\s?))\s*([67]\d{2})\s*(\d{3})\s*(\d{3})'
    )
    # Directories to scan (relative to repo root).
    _SCAN_DIRS = ('templates', 'assets/js', 'partials')
    # Extensions to scan.
    _EXTENSIONS = {'.html', '.js', '.css'}

    def _extract_digits(self, match: re.Match) -> str:
        return '420' + match.group(1) + match.group(2) + match.group(3)

    def _scan_file(self, path: Path) -> list[str]:
        violations = []
        try:
            content = path.read_text(encoding='utf-8')
        except (UnicodeDecodeError, PermissionError):
            return violations
        for m in self._PHONE_RE.finditer(content):
            digits = self._extract_digits(m)
            if digits not in ALLOWED_NUMBERS:
                violations.append(f'{path.relative_to(_REPO_ROOT)}:{m.group(0).strip()!r}')
        return violations

    def test_no_disallowed_phones_in_templates_and_js(self):
        """ALLOWED_NUMBERS contains only the Opletalova phone; forbidden numbers must not appear."""
        violations = []
        for subdir in self._SCAN_DIRS:
            scan_path = _REPO_ROOT / subdir
            if not scan_path.exists():
                continue
            for root, dirs, files in os.walk(scan_path):
                dirs[:] = [d for d in dirs if not d.startswith('.')]
                for fname in files:
                    if Path(fname).suffix in self._EXTENSIONS:
                        violations.extend(self._scan_file(Path(root) / fname))
        if violations:
            self.fail(
                'Non-allowed phone numbers found in templates/JS:\n  '
                + '\n  '.join(violations)
            )

    def test_context_has_opletalova_phone(self):
        """Every rendered public page must contain the Opletalova phone number."""
        for lang in ('cs', 'en', 'ru'):
            response = self.client.get(f'/{lang}/')
            self.assertContains(response, PHONE_A_DISPLAY, msg_prefix=f'lang={lang}')

    def test_context_has_no_soukenicka_phone(self):
        """No rendered public page may contain the retired Soukenická number."""
        pages = [
            '/cs/', '/en/', '/ru/',
            '/cs/kontakty/', '/en/kontakty/', '/ru/kontakty/',
        ]
        for path in pages:
            response = self.client.get(path)
            if response.status_code not in (200, 301, 302):
                continue
            content = response.content.decode('utf-8', errors='replace')
            self.assertNotIn('778 622 334', content, msg=f'778 622 334 found on {path}')
            self.assertNotIn('778622334', content, msg=f'778622334 found on {path}')

    def test_context_has_no_forbidden_phone(self):
        """No rendered public page may contain any phone number other than Opletalova."""
        pages = [
            '/cs/', '/en/', '/ru/',
            '/cs/kontakty/', '/en/kontakty/', '/ru/kontakty/',
        ]
        for path in pages:
            response = self.client.get(path)
            if response.status_code not in (200, 301, 302):
                continue
            content = response.content.decode('utf-8', errors='replace')
            foreign = foreign_phones(content, ALLOWED_NATIONALS)
            self.assertEqual(
                foreign, set(),
                msg=f'Foreign phone(s) {foreign!r} found on {path}',
            )

    def test_whatsapp_redirect_targets_opletalova(self):
        """booking_out?studio=opletalova must redirect to the Opletalova WA number."""
        response = self.client.get(
            '/cs/booking/out/?placement=test&studio=opletalova', follow=False
        )
        location = response.get('Location', '')
        self.assertIn(PHONE_A_WA_DIGITS, location, msg='studio=opletalova must use Opletalova number')
        self.assertNotIn('607365598', location)

    def test_whatsapp_redirect_soukenicka_falls_back_to_opletalova(self):
        """booking_out?studio=soukenicka must now redirect to Opletalova (retired studio)."""
        response = self.client.get(
            '/cs/booking/out/?placement=test&studio=soukenicka', follow=False
        )
        location = response.get('Location', '')
        self.assertIn(PHONE_A_WA_DIGITS, location, msg='studio=soukenicka must now use Opletalova number')
        self.assertNotIn('778622334', location)


class PhoneScrubMiddlewareTests(TestCase):
    """Guard: PhoneScrubMiddleware rewrites foreign numbers, never errors."""

    def _make_response(self, body: str, path: str = '/'):
        from django.test import RequestFactory
        from apps.core.middleware import PhoneScrubMiddleware

        factory = RequestFactory()
        request = factory.get(path)

        def get_response(_req):
            from django.http import HttpResponse
            return HttpResponse(body, content_type='text/html; charset=utf-8')

        mw = PhoneScrubMiddleware(get_response)
        return mw(request)

    def test_foreign_numbers_rewritten_and_original_status_kept(self):
        """A page with 607, 777, 778 and an unrelated 731 number returns 200 with foreign_phones empty."""
        body = (
            '<p>+420 607 365 598 tel:+420607365598 wa.me/420607365598 +420 731 234 567</p>'
        )
        resp = self._make_response(body)
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode()
        self.assertEqual(foreign_phones(content, ALLOWED_NATIONALS), set())

    def test_soukenicka_number_rewritten_to_opletalova(self):
        """The 778 number is now foreign and must be rewritten to the Opletalova number."""
        body = '<p>+420 778 622 334</p>'
        resp = self._make_response(body)
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode()
        self.assertNotIn('778', content)
        self.assertIn('776 599 705', content)
        self.assertEqual(foreign_phones(content, ALLOWED_NATIONALS), set())

    def test_old_opletalova_number_rewritten(self):
        """The old Opletalova number (misused, retired 2026-12-14) is foreign in every notation."""
        body = (
            '<p><a href="tel:+420797669633">+420 797 669 633</a> '
            '<a href="https://wa.me/420797669633">WA</a> 797-669-633</p>'
        )
        resp = self._make_response(body)
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode()
        self.assertNotIn('797669633', content.replace(' ', '').replace('-', ''))
        self.assertIn('776 599 705', content)
        self.assertEqual(foreign_phones(content, ALLOWED_NATIONALS), set())

    def test_non_phone_digit_runs_are_byte_identical(self):
        """Cloudinary URL, bare IDs, prices, timestamps must not be touched."""
        cases = [
            'https://res.cloudinary.com/x/image/upload/v1607365598/sample.jpg',
            'v1420123456789',
            'id=420111222333444',
            '1 420 Kč',
            '2026-12-08 13:05:59',
        ]
        for case in cases:
            body = f'<p>{case}</p>'
            with self.subTest(case=case):
                resp = self._make_response(body)
                self.assertEqual(resp.content.decode(), body)

    def test_admin_path_not_touched(self):
        """Admin responses must pass through unchanged."""
        body = '<p>+420 607 365 598</p>'
        resp = self._make_response(body, path='/admin/core/sitesettings/')
        self.assertEqual(resp.content.decode(), body)

    def test_exception_inside_scrub_returns_original_response(self):
        """An exception in scrub logic must not propagate — original response returned."""
        from django.test import RequestFactory
        from apps.core.middleware import PhoneScrubMiddleware
        from django.http import HttpResponse

        factory = RequestFactory()
        request = factory.get('/')

        def get_response(_req):
            return HttpResponse('+420 607 365 598', content_type='text/html')

        mw = PhoneScrubMiddleware(get_response)
        # Monkeypatch scrub_phones to raise
        import apps.core.middleware as mw_module
        orig = mw_module.scrub_phones
        try:
            mw_module.scrub_phones = lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("boom"))
            resp = mw(request)
            self.assertEqual(resp.status_code, 200)
            self.assertIn('607', resp.content.decode())  # original returned
        finally:
            mw_module.scrub_phones = orig


class NewOpletalovaNumberMigrationTests(TestCase):
    """Migration core.0018: +420 797 669 633 becomes +420 776 599 705 (2026-12-14)."""

    @staticmethod
    def _mig():
        from importlib import import_module
        return import_module('apps.core.migrations.0018_cislo_776_599_705_data')

    def test_swap_keeps_the_notation(self):
        swap = self._mig()._swap
        cases = {
            '+420 797 669 633': '+420 776 599 705',
            '+420797669633': '+420776599705',
            '00420797669633': '00420776599705',
            '797-669-633': '776-599-705',
            '797.669.633': '776.599.705',
            '+420&nbsp;797&nbsp;669&nbsp;633': '+420&nbsp;776&nbsp;599&nbsp;705',
            '+420\u00a0797\u00a0669\u00a0633': '+420\u00a0776\u00a0599\u00a0705',
            'tel:+420797669633': 'tel:+420776599705',
            'https://wa.me/420797669633?text=x': 'https://wa.me/420776599705?text=x',
            'https://api.whatsapp.com/send?phone=420797669633': (
                'https://api.whatsapp.com/send?phone=420776599705'
            ),
        }
        for old, new in cases.items():
            self.assertEqual(swap(old), new, msg=old)
            self.assertEqual(swap(new), new, msg=f'idempotent: {new}')

    def test_swap_leaves_other_numbers_and_digit_runs(self):
        swap = self._mig()._swap
        for text in ('+420 607 365 598', '+420 778 622 334', 'v1797669633', '7976696331'):
            self.assertEqual(swap(text), text, msg=text)

    def test_data_is_swapped_and_customer_data_is_not(self):
        from django.apps import apps as global_apps
        from apps.branches.models import Branch
        from apps.contact.models import ContactRequest
        from apps.core.models import LegacyRedirect
        from apps.faq.models import FAQ

        site = SiteSettings.load()
        SiteSettings.objects.filter(pk=site.pk).update(
            phone_primary='+420 797 669 633', whatsapp_number='420797669633'
        )
        branch = Branch.objects.create(name='Test', address='Opletalova', phone='+420797669633')
        faq = FAQ.objects.create(
            question_cs='Kde?', answer_cs='<a href="tel:+420797669633">+420 797 669 633</a>'
        )
        redirect = LegacyRedirect.objects.create(
            old_path='/stara-rezervace/', new_path='https://wa.me/420797669633'
        )
        request = ContactRequest.objects.create(
            name='Host', email='host@example.com', phone='+420 797 669 633', message='797 669 633'
        )

        self._mig()._forward(global_apps, None)

        site.refresh_from_db()
        self.assertEqual(site.phone_primary, '+420 776 599 705')
        self.assertEqual(site.whatsapp_number, '420776599705')
        branch.refresh_from_db()
        self.assertEqual(branch.phone, '+420776599705')
        faq.refresh_from_db()
        self.assertEqual(faq.answer_cs, '<a href="tel:+420776599705">+420 776 599 705</a>')
        redirect.refresh_from_db()
        self.assertEqual(redirect.new_path, 'https://wa.me/420776599705')
        request.refresh_from_db()
        self.assertEqual(request.phone, '+420 797 669 633')
        self.assertEqual(request.message, '797 669 633')
