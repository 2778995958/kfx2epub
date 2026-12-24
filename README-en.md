# kfx2epub

A tool for converting `KFX` / `KFX-ZIP` files to `EPUB`.

This tool is intended only for Japanese books.

## Languages

- [繁體中文](README.md)
- [English](README-en.md)
- [日本語](README-jp.md)

## Current Features

- Fixes EPUB3 XHTML output and keeps the simplified `<!DOCTYPE html>`.
- Adds a default `style-reset.css`, imported by `book-style.css` through `@import "style-reset.css";`, to centralize basic text layout styles.
- Uses a separate `fixed-layout-jp.css` for fixed-layout pages, keeping it separate from normal text styles.
- For fixed-layout comics that already have left/right page spreads, unmarked spread pages default to `rendition:page-spread-center`.
- Avoids linking unnecessary `book-style.css` from fixed-layout pages.
- Generates only CSS files that are actually linked by XHTML, reducing orphan CSS files.
- Supports batch conversion of `*.kfx` and `*.kfx-zip` files in a folder.
- Supports converting a single `.kfx` / `.kfx-zip` file.
- Supports dragging a single file or an entire folder onto `convert_kfx2epub.py`.
- When using drag-and-drop, output is still written to the `archived_epub` folder next to `convert_kfx2epub.py`.
- Automatically names output files in the `[Author] Book Title.epub` format.
- Automatically converts illegal filename characters into full-width safe characters.
- Organizes EPUB internal folders, XHTML, OPF, CSS, and image filenames for Japanese books, such as `item/standard.opf`, `navigation-documents.xhtml`, `p-cover.xhtml`, `p-toc.xhtml`, `p-fmatter-001.xhtml`, `p-001.xhtml`, `p-colophon.xhtml`, `book-style.css`, `style-reset.css`, `image/cover.ext`, `image/i-001.ext`, and `image/p-001.ext`.

## Features

- Scans folders for `*.kfx` and `*.kfx-zip` files.
- Processes a single `*.kfx` / `*.kfx-zip` file directly.
- Allows dragging a single file or an entire folder onto `convert_kfx2epub.py`.
- Converts files to EPUB.
- Automatically names output files as `[Author] Book Title.epub`.
- Automatically handles illegal filename characters.

## Dependencies

Python 3.10 or later is recommended.

Safe installation command:

```bash
python -m pip install lxml Pillow pypdf
```

- `lxml`: handles EPUB / XHTML / OPF XML structures.
- `Pillow`: handles image loading, size detection, and conversion.
- `pypdf`: handles PDF-related resources; the project already includes a bundled copy, but installing it separately is a safe fallback.

## Usage

### Command

```bash
python convert_kfx2epub.py [input_dir_or_file] [output_dir]
```

### Arguments

- `input_dir_or_file`
  - Input folder, or a single `.kfx` / `.kfx-zip` file.
  - Defaults to the `archived_kfx` folder next to the script.
- `output_dir`
  - Output folder.
  - Defaults to the `archived_epub` folder next to the script.

### Examples

#### 1. Use default folders

```bash
python convert_kfx2epub.py
```

Default input:

- `./archived_kfx`

Default output:

- `./archived_epub`

#### 2. Process a single file or folder

```bash
python convert_kfx2epub.py D:/books/sample.kfx-zip
```

You can also drag a single `.kfx` / `.kfx-zip` file, or an entire folder, onto `convert_kfx2epub.py`.

In this case, output is still written to the `archived_epub` folder next to `convert_kfx2epub.py`.

#### 3. Specify input and output folders

```bash
python convert_kfx2epub.py D:/books/kfx D:/books/epub
```

## Input Files

The tool processes the following files:

- `*.kfx-zip`
- `*.kfx`

## Output Result

Output filenames use this format:

```text
[Author] Book Title.epub
```

Example:

```text
[Yamada Taro] Sample Book.epub
```

If an EPUB with the same filename already exists in the output folder, the tool does not overwrite it. Instead, it places the duplicate in sequential duplicate-name folders under the output folder:

```text
archived_epub/dupname1/[Author] Book Title.epub
archived_epub/dupname2/[Author] Book Title.epub
archived_epub/dupname3/[Author] Book Title.epub
```

Duplicate detection is handled per individual filename. If different books each duplicate once, they are all placed in `dupname1`; the same book uses `dupname2`, `dupname3`, and so on only when that same filename is duplicated again. If a same-named file is deleted from a `dupnameN` folder, that folder may be reused by a later conversion of the same filename.

## EPUB Internal Filename Rules

The converted EPUB tries to use regular, readable internal filenames based on rules currently organized for Japanese books, avoiding hard-to-identify original internal names. These rules are not a guarantee that books from other regions or languages will be handled correctly.

### Main Folders and Files

- The EPUB content root folder is `item/`, replacing the common `OEBPS/` folder name.
- The OPF package file is `item/standard.opf`.
- The EPUB3 navigation document is `item/navigation-documents.xhtml`.
- The normal style file is `item/style/book-style.css`.
- The default reset style file is `item/style/style-reset.css`.

### XHTML

- The cover page is detected from `epub:type="cover"` in the EPUB3 `navigation-documents.xhtml` landmarks and named `item/xhtml/p-cover.xhtml`.
- The in-book table of contents page is detected from `epub:type="toc"` in the EPUB3 `navigation-documents.xhtml` landmarks and named `item/xhtml/p-toc.xhtml`.
- If `p-toc.xhtml` can be identified in the spine, XHTML files between cover and toc are named sequentially from `item/xhtml/p-fmatter-001.xhtml` according to spine order.
- Normal content pages after `p-toc.xhtml` are named sequentially from `item/xhtml/p-001.xhtml` according to spine order.
- If there is no toc, normal content pages use the `p-` sequence from `item/xhtml/p-001.xhtml` according to spine order.
- XHTML sequence numbers use at least 3 digits. If the count exceeds 999, the width expands automatically to 4 digits, 5 digits, and so on.
- If an EPUB3 toc nav item has the title text `奥付`, its target XHTML is named `item/xhtml/p-colophon.xhtml`.
- `epub:type="bodymatter"` / Beginning is not used to identify the cover or table of contents, to avoid false detection when it points to the same page as the cover.

### Images

- The image folder is `item/image/`.
- The cover image uses `item/image/cover.ext`.
- Illustration-style images are named sequentially from `item/image/i-001.ext`.
- Other normal images are named sequentially from `item/image/p-001.ext`.
- Image sequence numbers use at least 3 digits. If the number of images in the same type exceeds 999, the width expands automatically to 4 digits, 5 digits, and so on.
- `ext` means the actual image extension is preserved, such as `.jpg`, `.png`, or `.webp`.

Illustration-style images are detected from the final XHTML DOM. If an image is in a structure similar to `body > div > (optional) svg > img/image`, it is treated as an illustration image and uses the `i-` sequence. Other images use the `p-` sequence.

## Notes

- The input folder should contain only the KFX files you want to convert.
- To avoid converting the wrong file, using an unclean input source, or getting unexpected output, it is recommended to keep the original `.kfx` / `.kfx-zip` files so you can convert them again.
- If duplicate fragments or container errors occur, it is usually because the KFX package contains two AZW files. Re-acquiring the original file is recommended.

## Project Structure

- `convert_kfx2epub.py`: main program entry point.
- `kfxlib/`: KFX parsing and EPUB generation core.

## License

This project is distributed under the GNU General Public License v3.0; see the [LICENSE](LICENSE) file. `kfxlib` is derived from KFX Input by John Howell, which is licensed under GPL v3.

## Credits

This tool is based on and uses work related to KFX Input / kfxlib. Thanks to jhowell for developing and maintaining it.

Related discussion:

- [MobileRead: KFX Input plugin](https://www.mobileread.com/forums/showthread.php?t=291290)
