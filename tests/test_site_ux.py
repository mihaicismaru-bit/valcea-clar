import html
from datetime import datetime
from zoneinfo import ZoneInfo
import json
import re
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL_TZ = ZoneInfo('Europe/Bucharest')


class SiteUXContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, str(ROOT / 'scripts' / 'build.py')], check=True)
        subprocess.run([sys.executable, str(ROOT / 'scripts' / 'enrich_metadata.py')], check=True)
        cls.content = json.loads((ROOT / 'content' / 'articles.json').read_text(encoding='utf-8'))
        cls.articles = cls.content['articles']
        # Știrile IMOBILIARE apar doar la /imobiliare/, deci nu pot fi articolul principal.
        cls.lead = next(a for a in cls.articles if a.get('section') != 'IMOBILIARE')

    def read(self, rel):
        return (ROOT / '_site' / rel).read_text(encoding='utf-8')

    def test_home_is_continuous_story_first(self):
        home = self.read('index.html')
        self.assertIn('data-layout="continuous-story-first"', home)
        if self.content['current_story_ids']:
            self.assertIn('class="lead-grid"', home)
            self.assertIn('În Vâlcea, acum', home)
            self.assertIn('class="status"', home)
            self.assertNotIn('class="mission-strip"', home)
            # Each current story appears once (headline, plus its image link at most).
            for story_id in self.content['current_story_ids']:
                self.assertLessEqual(home.count(f'/stiri/{story_id}/"'), 2, story_id)
        else:
            self.assertIn('data-current-story-count="0"', home)
            self.assertIn('class="zero-current-state"', home)
            for article in self.articles:
                self.assertNotIn(f'/stiri/{article["id"]}/', home)
        self.assertIn('max-image-preview:large', home)
        self.assertIn('"@type":"NewsMediaOrganization"', home)

    def test_home_has_editorial_navigation(self):
        home = self.read('index.html')
        self.assertIn('Navigație principală', home)
        self.assertIn('Acasă', home)
        self.assertIn('Ultimele', home)
        self.assertIn('Despre', home)
        current_sections = {str(a.get('section', '')).strip() for a in self.articles if a.get('section')}
        self.assertTrue(current_sections)
        self.assertTrue(any(section in home for section in current_sections))

    def test_ultimele_is_current_not_archive(self):
        page = self.read('stiri/index.html')
        current_ids = {str(value) for value in self.content.get('current_story_ids') or []}
        self.assertIsInstance(self.content.get('current_story_ids'), list,
                              'current_story_ids must be explicit in production content')
        if not current_ids:
            self.assertIn('data-current-story-count="0"', page)
        for article in self.articles:
            headline = html.escape(str(article.get('headline') or ''))
            if str(article.get('id') or '') in current_ids:
                self.assertIn(headline, page)
            else:
                self.assertNotIn(headline, page)
                self.assertTrue(
                    (ROOT / '_site' / 'stiri' / str(article['id']) / 'index.html').is_file(),
                    'non-current durable archive route must remain public',
                )

    def test_article_contract(self):
        article_id = self.lead['id']
        article = self.read(f'stiri/{article_id}/index.html')
        self.assertIn('class="article-body"', article)
        self.assertIn('Surse și documente', article)
        self.assertIn('Distribuie articolul', article)
        self.assertIn('Redacția VÂLCEA CLAR', article)
        self.assertIn(
            f'<link rel="canonical" href="https://valceaclar.ro/stiri/{article_id}/">',
            article,
        )
        self.assertIn('"@type":"NewsArticle"', article)
        self.assertIn('property="og:type" content="article"', article)
        self.assertIn('name="twitter:card"', article)
        self.assertIn('max-image-preview:large', article)

    def test_article_exposes_product_aware_contract(self):
        article_id = self.lead['id']
        article = self.read(f'stiri/{article_id}/index.html')
        self.assertIn('data-product="', article)
        self.assertIn('class="section-badge"', article)
        # „VÂLCEA AZI” e formatul obișnuit: ca etichetă pe fiecare știre nu spune nimic
        self.assertNotIn('<span class="product-badge">VÂLCEA AZI</span>', article)
        css = self.read('assets/site.css')
        self.assertIn('Product-aware editorial grammar', css)
        self.assertIn('article[data-product="DOSAR"]', css)
        self.assertIn('article[data-product="CLARIFICĂM"]', css)
        self.assertIn('article[data-product="PAMFLET/SATIRĂ"]', css)

    def test_verified_archive_photos_have_visible_image_and_provenance(self):
        provenance = json.loads(self.read('media/provenance.json'))
        for article in self.articles:
            if article.get('image_provenance_status') != 'VERIFIED' or article.get('image_site_eligible') is False:
                continue
            with self.subTest(story_id=article['id']):
                page = self.read(f'stiri/{article["id"]}/index.html')
                self.assertIn(f'src="/media/{article["image"]}"', page)
                self.assertIn('data-photo-provenance="verified"', page)
                self.assertIn(html.escape(article['image_caption'], quote=True), page)
                if article.get('image_credit'):
                    self.assertIn(html.escape(article['image_credit'], quote=True), page)
                self.assertEqual(provenance['assets'][article['image']]['origin_url'], article['image_origin_url'])

    def test_editorial_cards_never_render_as_site_media(self):
        home = self.read('index.html')
        banned = ('Card editorial construit', 'VÂLCEA CLAR — card editorial')
        for marker in banned:
            self.assertNotIn(marker, home)
        for article in self.articles:
            fields = ' '.join(str(article.get(key) or '').lower() for key in (
                'image_caption', 'image_credit', 'image_rights_basis',
                'image_source_url', 'image_origin_url', 'image_fetch_url',
                'image_kind', 'visual_type', 'asset_type',
            ))
            if any(marker in fields for marker in (
                'card editorial', 'editorial card', 'editorial_card',
                'social card', 'social_card', 'original_editorial_layout',
                '/social/editorial/', 'social/editorial',
            )):
                page = self.read(f'stiri/{article["id"]}/index.html')
                visible = page.split('<main id="main">', 1)[1].split('</main>', 1)[0]
                self.assertNotIn(str(article.get('image') or ''), visible)
                self.assertNotIn(str(article.get('image_caption') or ''), visible)

    def test_navigation_uses_real_indexable_routes(self):
        home = self.read('index.html')
        self.assertIn('aria-label="Navigație principală"', home)
        self.assertIn('aria-label="Formate"', home)
        self.assertNotIn('href="/stiri/#', home)
        for href in ('/valcea-azi/', '/pe-scurt/', '/clarificam/', '/dosar/', '/sectiuni/administratie/'):
            self.assertIn(f'href="{href}"', home)
        for rel in ('valcea-azi/index.html', 'pe-scurt/index.html', 'clarificam/index.html', 'dosar/index.html', 'sectiuni/administratie/index.html'):
            self.assertTrue((ROOT / '_site' / rel).is_file(), rel)

    def test_sitemaps_are_google_friendly(self):
        sitemap = ROOT / '_site' / 'sitemap.xml'
        news = ROOT / '_site' / 'news-sitemap.xml'
        self.assertTrue(sitemap.is_file())
        self.assertTrue(news.is_file())
        root = ET.parse(sitemap).getroot()
        ns = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
        urls = root.findall('s:url', ns)
        locs = [row.find('s:loc', ns).text for row in urls]
        self.assertEqual(len(locs), len(set(locs)))
        self.assertTrue(all('#' not in value for value in locs))
        self.assertIn('https://valceaclar.ro/clarificam/', locs)
        self.assertIn('https://valceaclar.ro/sectiuni/administratie/', locs)
        article_loc = f'https://valceaclar.ro/stiri/{self.lead["id"]}/'
        row = next(row for row in urls if row.find('s:loc', ns).text == article_loc)
        self.assertIsNotNone(row.find('s:lastmod', ns))

        news_root = ET.parse(news).getroot()
        news_ns = {
            's': 'http://www.sitemaps.org/schemas/sitemap/0.9',
            'n': 'http://www.google.com/schemas/sitemap-news/0.9',
        }
        news_urls = news_root.findall('s:url', news_ns)
        self.assertGreaterEqual(len(news_urls), 1)
        self.assertTrue(any(
            row.find('s:loc', news_ns).text == article_loc
            for row in news_urls
        ))
        news_locs = {row.find('s:loc', news_ns).text for row in news_urls}
        for article in self.articles:
            if article.get('section') == 'IMOBILIARE':
                loc = f'https://valceaclar.ro/stiri/{article["id"]}/'
                self.assertIn(loc, locs)
                self.assertNotIn(loc, news_locs)
        robots = self.read('robots.txt')
        self.assertIn('Sitemap: https://valceaclar.ro/sitemap.xml', robots)
        self.assertIn('Sitemap: https://valceaclar.ro/news-sitemap.xml', robots)

    def test_benchmark_product_ux_contract(self):
        home = self.read('index.html')
        if self.content['current_story_ids']:
            # Formats are listed in the footer, not promoted on the front page.
            self.assertNotIn('class="editorial-products"', home)
            self.assertIn('<nav aria-label="Formate">', home)
        else:
            self.assertIn('data-current-story-count="0"', home)
            self.assertNotIn('class="editorial-products"', home)
        article = self.read(f'stiri/{self.lead["id"]}/index.html')
        self.assertIn('min de citit', article)
        self.assertIn('class="related-stories"', article)
        self.assertIn('Mai citește', article)
        self.assertIn('Publicat ', article)

    def test_editorial_2026_visual_theme_contract(self):
        home = self.read('index.html')
        css = self.read('assets/site.css')
        self.assertIn('class="theme-editorial-2026 ', home)
        self.assertIn('name="theme-color" content="#f5f2ec"', home)
        self.assertIn('Editorial 2026 visual refresh', css)
        self.assertIn('--display:"Iowan Old Style"', css)
        self.assertIn('.theme-editorial-2026 .lead-grid', css)
        self.assertIn('.theme-editorial-2026 .article-body', css)
        self.assertIn('@media(max-width:620px)', css)

    def test_unde_iesim_is_event_discovery_product(self):
        page = self.read('unde-iesim/index.html')
        self.assertIn('class="event-hub ghid"', page)
        self.assertIn('Agenda verificată', page)
        self.assertRegex(page, r'[Vv]erificat')
        events = json.loads((ROOT / 'content' / 'events.json').read_text(encoding='utf-8')).get('events') or []
        today = datetime.now(LOCAL_TZ).date().isoformat()
        upcoming = [e for e in events if str(e.get('event_end') or e.get('event_start') or '')[:10] >= today
                    and str(e.get('status') or '') not in {'cancelled', 'past'}]
        past = [e for e in events if e not in upcoming]
        # agenda adună știrile noastre și programul sălilor; fiecare card știe până când rămâne afișat
        self.assertGreaterEqual(page.count('class="event-card"'), len(upcoming))
        self.assertEqual(page.count('class="event-card"'), page.count('data-pana="'))
        self.assertIn('Trimite evenimentul', page)
        for event in upcoming:
            # știrea e legată din agendă sau din pagina evenimentului, dacă spectacolul e și în programul sălii
            legatura = f'href="/stiri/{event["story_id"]}/"' if event.get('story_id') else html.escape(str(event['title']))
            pagini = [page] + [p.read_text(encoding='utf-8') for p in (ROOT / '_site' / 'unde-iesim' / 'eveniment').glob('*/index.html')]
            self.assertTrue(any(legatura in p for p in pagini), event['title'])
        # titlul singur nu ajunge: același spectacol se poate juca din nou la altă dată
        carduri = [(card.split('data-start="', 1)[1][:10], card.split('</article>', 1)[0]) for card in page.split('class="event-card"')[1:]]
        for event in past:
            ziua = str(event.get('event_start') or event.get('start') or '')[:10]
            ramase = [zi for zi, card in carduri if zi == ziua and html.escape(str(event['title'])) in card]
            self.assertEqual(ramase, [], f'{event["title"]}: evenimentele trecute nu se afișează')
        self.assertNotIn('editorial_card', page)
        css = self.read('assets/site.css')
        self.assertIn('UNDE IEȘIM — event discovery UX', css)
        self.assertIn('.event-card', css)
        self.assertIn('.event-cta', css)

    def test_unde_iesim_is_promoted_and_historical_editions_are_retired(self):
        home = self.read('index.html')
        self.assertIn('class="nav-event-link"', home)
        if 'class="home-local-life home-events"' in home:
            self.assertIn('Agenda VÂLCEA CLAR', home)
            self.assertIn('Vezi ghidul complet', home)
        self.assertNotIn('Ediții anterioare', home)
        self.assertNotIn('/editii/', home)
        self.assertFalse((ROOT / '_site' / 'editii').exists())
        sitemap = self.read('sitemap.xml')
        self.assertNotIn('/editii/', sitemap)

    def test_local_life_hub_routes_and_compact_home_ux(self):
        home = self.read('index.html')
        # scurtăturile spre ghiduri sunt mereu sus; cele fără date (azi: sport) nu apar
        nav = home.split('acces-rapid"', 1)[1].split('</nav>', 1)[0]
        self.assertLess(home.index('acces-rapid"'), home.index('class="lead-grid"'))
        self.assertNotIn('/unde-iesim/sport/', nav)
        for path in ('/unde-iesim/meniul-zilei/', '/unde-iesim/restaurante/', '/unde-iesim/cinema/', '/imobiliare/'):
            self.assertIn(f'href="{path}"', nav)
        routes = (
            'unde-iesim/sport/index.html',
            'unde-iesim/cinema/index.html',
            'unde-iesim/teatru/index.html',
            'unde-iesim/concerte/index.html',
            'unde-iesim/loc/cinema-city/index.html',
            'assets/cultura.js',
            'unde-iesim/restaurante/index.html',
            'unde-iesim/meniul-zilei/index.html',
            'unde-iesim/fitness/index.html',
        )
        for rel in routes:
            self.assertTrue((ROOT / '_site' / rel).is_file(), rel)
        self.assertIn('Următoarele meciuri importante', self.read('unde-iesim/sport/index.html'))
        self.assertIn('Cinema City', self.read('unde-iesim/cinema/index.html'))
        self.assertIn('Unde mâncăm în Vâlcea', self.read('unde-iesim/restaurante/index.html'))
        self.assertIn('Au de obicei meniul zilei', self.read('unde-iesim/meniul-zilei/index.html'))
        self.assertIn('SĂLI DE FITNESS', self.read('unde-iesim/fitness/index.html'))
        sitemap = self.read('sitemap.xml')
        for path in (
            '/unde-iesim/sport/',
            '/unde-iesim/cinema/',
            '/unde-iesim/teatru/',
            '/unde-iesim/concerte/',
            '/unde-iesim/loc/filarmonica/',
            '/unde-iesim/restaurante/',
            '/unde-iesim/meniul-zilei/',
            '/unde-iesim/fitness/',
            '/unde-iesim/fitness/apex-centrum/',
        ):
            self.assertIn('https://valceaclar.ro' + path, sitemap)
        # comparația de prețuri dispare singură când prețurile nu mai sunt verificate la zi, odată cu trimiterea spre ea
        preturi = '/unde-iesim/fitness/preturi/'
        self.assertEqual('https://valceaclar.ro' + preturi in sitemap, f'href="{preturi}"' in self.read('unde-iesim/fitness/index.html'))
        css = self.read('assets/site.css')
        self.assertIn('LOCAL LIFE HUB — compact discovery UX', css)
        self.assertIn('.home-local-life-grid', css)

    def test_readers_are_invited_back(self):
        article = self.read(f'stiri/{self.lead["id"]}/index.html')
        for page in (self.read('index.html'), self.read('stiri/index.html'), article):
            self.assertIn('class="urmareste"', page)
            self.assertIn('href="https://www.facebook.com/valceaclar"', page)
        # distribuirea vine după text, când cititorul știe dacă merită
        self.assertLess(article.index('class="article-body"'), article.index('class="share-bar"'))

    def test_no_guide_promotion_under_safety_news(self):
        safety = [a for a in self.articles if a['section'] in ('SIGURANȚĂ', 'URGENȚE')]
        self.assertTrue(safety)
        for article in safety:
            self.assertNotIn('class="ghid-propus"', self.read(f'stiri/{article["id"]}/index.html'), article['id'])
        self.assertTrue(any(
            'class="ghid-propus"' in self.read(f'stiri/{a["id"]}/index.html') for a in self.articles if a not in safety))

    def test_related_stories_are_recent(self):
        article = self.read(f'stiri/{self.lead["id"]}/index.html')
        related = article.split('class="related-stories"', 1)[1].split('</section>', 1)[0]
        self.assertEqual(related.count('class="stream-story'), 4)
        by_date = sorted((a for a in self.articles if a['id'] != self.lead['id'] and a.get('section') != 'IMOBILIARE'), key=lambda a: a['published'], reverse=True)
        self.assertIn(f'/stiri/{by_date[0]["id"]}/', related)

    def test_latest_is_chronological(self):
        page = self.read('stiri/index.html')
        times = re.findall(r'<time datetime="([^"]+)"', page)
        self.assertEqual(times, sorted(times, reverse=True))

    def test_every_page_has_icon_and_shared_links_have_image(self):
        self.assertTrue((ROOT / '_site/assets/icon.png').is_file())
        self.assertTrue((ROOT / '_site/assets/share.png').is_file())
        for rel in ['index.html'] + [f'stiri/{a["id"]}/index.html' for a in self.articles]:
            page = self.read(rel)
            self.assertIn('rel="icon"', page)
            self.assertEqual(page.count('property="og:image"'), 1, rel)

    def test_footer_lists_only_formats_with_articles(self):
        footer = self.read('index.html').split('<nav aria-label="Formate">', 1)[1].split('</nav>', 1)[0]
        for path in re.findall(r'href="(/[^"]+/)"', footer):
            self.assertNotIn('class="empty-state"', self.read(path.strip('/') + '/index.html'), path)

    def test_business_page_sells_nothing(self):
        page = self.read('pentru-firme/index.html')
        self.assertIn('Acum nu publicăm reclamă plătită', page)
        self.assertIn('href="/pentru-firme/"', self.read('index.html'))
        self.assertIn('https://valceaclar.ro/pentru-firme/', self.read('sitemap.xml'))

    def test_site_verifier_still_passes(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / 'scripts' / 'verify.py')],
            text=True,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
