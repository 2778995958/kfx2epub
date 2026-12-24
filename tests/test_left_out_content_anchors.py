import io
import logging
import posixpath
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from lxml import etree
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kfxlib import JobLog, YJ_Book, set_logger
from kfxlib.ion import IS, IonAnnotation, IonBLOB, IonSExp, IonStruct
from kfxlib.kfx_container import KfxContainer
from kfxlib.yj_container import YJFragment
from kfxlib.yj_to_epub import KFX_EPUB

CONTAINER_ID = "CR!SYNTHETIC0000000000000000000"
XHTML = "{http://www.w3.org/1999/xhtml}"
POSITIONS = {
    "before": 1001, "table": 1002, "alternate": 1003, "excluded": 1004, "link": 1005,
    "body": 1011, "row": 1012, "cell": 1013, "cell text": 1014, "template": 1015,
    "nowhere": 1999}  # not in the book


def struct(*pairs):
    return IonStruct(*(IS(item) if index % 2 == 0 else item for index, item in enumerate(pairs)))


def condition(*items):
    return IonSExp([IS(item) if isinstance(item, str) else item for item in items])


def build_book(path, target, pages=()):
    """Write a small DRM-free book with a contents entry and a link to the target."""
    book = YJ_Book(io.BytesIO())
    symbol = book.symtab.create_local_symbol
    texts = []

    def add(ftype, value, fid=None):
        book.fragments.append(YJFragment(ftype=ftype, fid=fid, value=value))

    def element(name, kind, *pairs):
        return struct("$155", POSITIONS[name], "$159", IS(kind), *pairs)

    def paragraph(name, text, *pairs):
        texts.append(text)
        return element(name, "$269", "$145", struct("name", text_name, "$403", len(texts) - 1), *pairs)

    def nav_unit(label, name):
        return IonAnnotation([IS("$393")], struct(
            "$241", struct("$244", label), "$246", struct("$155", POSITIONS[name], "$143", 0)))

    title = [struct("$492", key, "$307", value) for key, value in [
        ("title", "Synthetic Book"), ("author", "Ada Example"), ("ASIN", "SYNTHTEXT1"),
        ("content_id", "SYNTHTEXT1"), ("language", "en"), ("cde_content_type", "EBOK")]]
    add("$490", struct("$491", [struct("$495", "kindle_title_metadata", "$258", title)]))
    add("$593", [struct("$492", "kfxgen.textBlock", "version", 1)])

    image, image_data = symbol("eA0"), io.BytesIO()
    Image.new("RGB", (60, 80), "red").save(image_data, "JPEG")
    symbol("resource/rsrcA0")
    add("$164", struct(
        "$175", image, "$161", IS("$285"), "$162", "image/jpg", "$422", 60, "$423", 80,
        "$165", "resource/rsrcA0"), image)
    add("$417", IonBLOB(image_data.getvalue()), IS("resource/rsrcA0"))

    text_name, story, alternate, anchor = symbol("tC0"), symbol("lS0"), symbol("lA0"), symbol("aL0")
    add("$259", struct("$176", alternate, "$146", [element("alternate", "$271", "$175", image)]), alternate)
    small_screen = condition(
        "$292", condition("$293", condition("$659", "$751")), condition("$750", "$752"))

    cell = element("cell", "$270", "$146", [paragraph("cell text", "Table text.")])
    row = element("row", "$279", "$146", [cell])
    content = [
        paragraph("before", "Text before."),
        element(
            "table", "$278", "$146", [element("body", "$454", "$146", [row])],
            "$683", [struct("$687", IS("$749"), "$749", alternate, "$592", small_screen)]),
        paragraph("excluded", "Left out.", "$591", condition("$659", "$827")),
        paragraph("link", "A link", "$142", [struct("$143", 0, "$144", 6, "$179", anchor)])]
    add("$266", struct("$180", anchor, "$183", struct("$155", POSITIONS[target], "$143", 0)), anchor)
    add("$145", struct("name", text_name, "$146", texts), text_name)

    section = symbol("cS0")
    template = element("template", "$270", "$156", IS("$323"), "$176", story)
    add("$260", struct("$174", section, "$141", [template]), section)
    add("$259", struct("$176", story, "$146", content), story)

    containers = [IonAnnotation([IS("$391")], struct(
        "$235", IS("$212"), "$239", symbol("nT1"),
        "$247", [nav_unit("Start", "before"), nav_unit("Target", target)]))]
    if pages:
        containers.append(IonAnnotation([IS("$391")], struct(
            "$235", IS("$237"), "$239", symbol("nP1"),
            "$247", [nav_unit(str(number), name) for number, name in enumerate(pages, 1)])))
    add("$389", [struct("$178", IS("$351"), "$392", containers)])
    orders = [struct("$178", IS("$351"), "$170", [section])]
    add("$538", struct("$169", orders, "max_id", 2000))
    add("$258", struct("$169", orders))

    positions = book.collect_content_position_info()
    book.create_position_map(positions)
    book.create_location_map(book.generate_approximate_locations(positions))
    add("$270", struct(
        "$409", CONTAINER_ID, "$161", "KFX main", "$587", "kfxlib-synthetic", "$588", "", "version", 2))
    book.rebuild_container_entity_map(CONTAINER_ID)
    book.replace_symbol_table_import()
    path.write_bytes(KfxContainer(book.symtab, fragments=book.fragments).serialize())


class LeftOutContentAnchorsTest(unittest.TestCase):
    def convert(self, target, pages=()):
        """Return the log and {link text: text of its target}; every target must exist."""
        logger = logging.getLogger("left-out-content")
        logger.addHandler(logging.NullHandler())
        logger.propagate = False
        job_log = set_logger(JobLog(logger))
        self.addCleanup(set_logger, None)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "book.kfx"
            build_book(path, target, pages)
            book = YJ_Book(str(path))
            book.decode_book()
            data = KFX_EPUB(book).decompile_to_epub()

        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            documents = {
                name: etree.fromstring(zf.read(name)) for name in zf.namelist() if name.endswith(".xhtml")}

        self.assertTrue(any("A link" in "".join(root.itertext()) for root in documents.values()))
        links = {}
        for name, root in documents.items():
            for a in root.iter(XHTML + "a"):
                href = a.get("href")
                if href is None:
                    continue
                path, _, fragment = href.partition("#")
                linked = posixpath.normpath(posixpath.join(posixpath.dirname(name), path)) if path else name
                self.assertIn(linked, documents)
                found = [e for e in documents[linked].iter("{*}*") if e.get("id") == fragment]
                self.assertTrue(found or not fragment, href)
                links["".join(a.itertext())] = "".join(found[0].itertext()).strip() if found else ""
        return job_log, links

    def test_left_out_content_leads_to_the_nearest_kept_element(self):
        for target in ["alternate", "excluded"]:
            with self.subTest(target=target):
                job_log, links = self.convert(target)
                self.assertEqual(links["Target"], "Table text.")
                self.assertEqual(links["A link"], "Table text.")
                self.assertEqual(job_log.errors + job_log.warnings, [])

    def test_missing_position_leaves_no_link_and_one_warning(self):
        job_log, links = self.convert("nowhere")
        self.assertEqual(list(links), ["Start"])
        self.assertEqual(job_log.errors, [])
        self.assertEqual(len(job_log.warnings), 1)
        self.assertIn('link "A link", contents entry "Target"', job_log.warnings[0])

    def test_missing_page_is_silent_without_a_page_list(self):
        job_log, _ = self.convert("before", pages=["before", "nowhere"])
        self.assertEqual(job_log.errors + job_log.warnings, [])

    def test_page_marker_id_that_a_link_uses_is_kept(self):
        _, links = self.convert("excluded", pages=["table"])
        self.assertEqual(links["A link"], "Table text.")


if __name__ == "__main__":
    unittest.main()
