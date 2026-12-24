import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kfxlib import YJ_Book
from kfxlib.ion import IS, IonAnnotation, IonStruct
from kfxlib.kfx_container import KfxContainer
from kfxlib.yj_container import YJFragment
from kfxlib.yj_to_epub import KFX_EPUB

CONTAINER_ID = "CR!SYNTHETIC0000000000000000000"
CHAPTERS = [["First Chapter", "Invented text."], ["Second Chapter", "More invented text."]]


def struct(*pairs):
    return IonStruct(*(IS(item) if index % 2 == 0 else item for index, item in enumerate(pairs)))


def build_book(path):
    """Write a small DRM-free reflowable book without page numbers."""
    book = YJ_Book(io.BytesIO())
    symbol = book.symtab.create_local_symbol

    def add(ftype, value, fid=None):
        book.fragments.append(YJFragment(ftype=ftype, fid=fid, value=value))

    title = [struct("$492", key, "$307", value) for key, value in [
        ("title", "Synthetic Book"), ("author", "Ada Example"), ("ASIN", "SYNTHTEXT1"),
        ("content_id", "SYNTHTEXT1"), ("language", "en"), ("cde_content_type", "EBOK")]]
    add("$490", struct("$491", [struct("$495", "kindle_title_metadata", "$258", title)]))
    add("$593", [struct("$492", "kfxgen.textBlock", "version", 1)])

    sections, toc = [], []
    for index, texts in enumerate(CHAPTERS):
        name, section, story = symbol("tC%d" % index), symbol("cS%d" % index), symbol("lS%d" % index)
        eid = 1000 + 10 * index
        add("$145", struct("name", name, "$146", texts), name)
        content = [
            struct("$155", eid + n, "$159", IS("$269"), "$145", struct("name", name, "$403", n))
            for n in range(len(texts))]
        template = struct("$155", eid + 9, "$159", IS("$270"), "$156", IS("$323"), "$176", story)
        add("$260", struct("$174", section, "$141", [template]), section)
        add("$259", struct("$176", story, "$146", content), story)
        sections.append(section)
        toc.append(IonAnnotation([IS("$393")], struct(
            "$241", struct("$244", texts[0]), "$246", struct("$155", eid, "$143", 0))))

    container = IonAnnotation([IS("$391")], struct(
        "$235", IS("$212"), "$239", symbol("nT1"), "$247", toc))
    add("$389", [struct("$178", IS("$351"), "$392", [container])])
    orders = [struct("$178", IS("$351"), "$170", sections)]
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


class RequestedPageNumbersTest(unittest.TestCase):
    def navigation(self, **decode_options):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "book.kfx"
            build_book(path)
            book = YJ_Book(str(path))
            book.decode_book(**decode_options)
            data = KFX_EPUB(book).decompile_to_epub()
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            return zf.read("item/navigation-documents.xhtml")

    def test_requested_page_numbers_are_written(self):
        self.assertIn(b'epub:type="page-list"', self.navigation(set_approximate_pages=0))

    def test_no_page_list_by_default(self):
        navigation = self.navigation()
        self.assertIn(b"First Chapter", navigation)
        self.assertNotIn(b'epub:type="page-list"', navigation)


if __name__ == "__main__":
    unittest.main()
