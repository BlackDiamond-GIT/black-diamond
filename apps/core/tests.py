import os
import re
from html import unescape
from pathlib import Path

from django.test import TestCase
from django.utils.html import strip_tags

from apps.core.management.commands.seed_site import _rewrite_retired_service_links
from apps.core.models import SiteSettings
from apps.core.phone_constants import ALLOWED_NUMBERS, PHONE_MAIN_DISPLAY, PHONE_MAIN_WA_DIGITS
from apps.core.seed_data_services import SERVICES
from apps.services.models import Service

_REPO_ROOT = Path(__file__).resolve().parents[2]


class PublicCompanyDetailsTests(TestCase):
    def test_site_settings_defaults_use_requested_contact(self):
        site = SiteSettings.load()

        self.assertEqual(site.address, 'Opletalova 1566/30, 110 00 Praha')
        self.assertEqual(site.phone_primary, '+420 607 365 598')
        self.assertEqual(site.whatsapp_number, '420607365598')
        self.assertEqual(site.get_rotation_phones(), ['+420 607 365 598'] * 3)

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
        self.assertContains(contact, '+420 607 365 598')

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
    """Guard: fail if any non-allowed Czech mobile number appears in templates or code.

    Only 420607365598 / 420797669633 / 420778622334 are permitted.
    Owner's decision 2026-10-30.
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

    def test_context_phone_is_main(self):
        for lang in ('cs', 'en', 'ru'):
            response = self.client.get(f'/{lang}/')
            self.assertContains(response, PHONE_MAIN_DISPLAY)

    def test_whatsapp_redirect_targets_main(self):
        # The booking/out endpoint may have a language prefix applied by middleware.
        # Follow the first redirect (lang prefix) then check the wa.me location.
        response = self.client.get('/cs/booking/out/?placement=test', follow=False)
        location = response.get('Location', '')
        self.assertIn(PHONE_MAIN_WA_DIGITS, location, msg='WA redirect must use MAIN number')
