#!/usr/bin/env python3
"""Create editable equations and check engineering disclosure DOCX files."""

from __future__ import annotations

import argparse
from io import BytesIO
from pathlib import Path
import re
import unicodedata
from zipfile import ZipFile

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from PIL import Image

from math_to_omml import latex_to_omml

CHAPTERS = (
    ('一', '发明名称'), ('二', '技术领域'), ('三', '背景技术'), ('四', '技术问题'),
    ('五', '技术方案'), ('六', '保护点'), ('七', '技术优点'), ('八', '替代方案'), ('九', '技术资料'),
)
BIT_HEADER = ('北京理工大学专利中心', 'bitipc@163.com', '010-68918340')
BIT_COVER = ('发明名称', '申请人', '申报类型', '发明人', '技术联系人', '特殊情况说明')
FIGURE = re.compile(r'图\s*([1-9]\d*)(?!\d)')
CAPTION = re.compile(r'^图\s*([1-9]\d*)(?!\d)\s*[:：.．]?\s*\S')
EQUATION = re.compile(r'[（(]([1-9]\d*)[）)]')
RAW_MATH = re.compile(r'[_{}$]|\\[a-zA-Z]{2,}')


def title_length(title):
    return sum(not character.isspace() for character in unicodedata.normalize('NFC', title))


def append_math(paragraph, latex):
    """Append native inline Word math, including in table cells."""
    equation = latex_to_omml(latex, display=False)
    text = ''.join(node.text or '' for node in equation.iter(qn('m:t')))
    if not text.strip() or re.search(r'\\[a-zA-Z]{2,}|[_$]', text):
        raise ValueError(f'公式转换未完成：{latex}')
    paragraph._p.append(equation)


def add_numbered_equation(document, latex, number):
    """Center the equation and right-align its number within the current section."""
    if not isinstance(number, int) or number < 1:
        raise ValueError('公式编号须为正整数')
    section = document.sections[-1]
    width = section.page_width - section.left_margin - section.right_margin - (section.gutter or 0)
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    fmt = paragraph.paragraph_format
    fmt.left_indent = fmt.right_indent = fmt.first_line_indent = 0
    fmt.keep_together = True
    fmt.tab_stops.add_tab_stop(width // 2, WD_TAB_ALIGNMENT.CENTER)
    fmt.tab_stops.add_tab_stop(width, WD_TAB_ALIGNMENT.RIGHT)
    paragraph.add_run('\t')
    append_math(paragraph, latex)
    paragraph.add_run(f'\t（{number}）')
    return paragraph


def keep_layout(document):
    """Bind figures to their captions and compact tables across their rows."""
    body = document.element.body
    for node in body.xpath('.//w:p[.//w:drawing or .//w:pict]'):
        Paragraph(node, document).paragraph_format.keep_with_next = True
    for table in body.xpath('.//w:tbl'):
        rows = table.xpath('./w:tr')
        for index, row in enumerate(rows):
            compact = len(rows) <= 8
            header = index == 0 or bool(row.xpath(
                './w:trPr/w:tblHeader[not(@w:val="false" or @w:val="0" or @w:val="off")]'
            ))
            if not compact and not header:
                continue
            properties = row.get_or_add_trPr()
            cant_split = properties.find(qn('w:cantSplit'))
            if cant_split is None:
                cant_split = OxmlElement('w:cantSplit')
                properties.insert_element_before(cant_split, 'w:trHeight', 'w:tblHeader')
            cant_split.set(qn('w:val'), '1')
            for node in row.xpath('./w:tc/w:p'):
                Paragraph(node, document).paragraph_format.keep_with_next = index < len(rows) - 1


def text_of(node):
    return ''.join(text.text or '' for text in node.iter(qn('w:t'))).strip()


def keeps_with_next(node):
    return bool(node.xpath('./w:pPr/w:keepNext[not(@w:val="false" or @w:val="0" or @w:val="off")]'))


def check_chapters(document, bit, errors):
    body = document.element.body
    paragraphs = [text_of(node) for node in body.xpath('./w:p')]
    indices = []
    for number, key in CHAPTERS:
        hits = [i for i, text in enumerate(paragraphs)
                if re.match(rf'^{number}\s*[、.．]', text) and key in text]
        if len(hits) != 1:
            errors.append(f'章节 {number}（{key}）应出现一次，实际 {len(hits)} 次')
        else:
            indices.append(hits[0])
    if len(indices) != len(CHAPTERS):
        return
    if indices != sorted(indices):
        errors.append('九大章节顺序有误')
        return
    name = next((text for text in paragraphs[indices[0] + 1:indices[1]] if text), '')
    if not 1 <= title_length(name) <= 25:
        errors.append(f'第一部分题名须为 1–25 个可见字符，实得 {title_length(name)}')
    tables = body.xpath('./w:tbl')
    fields = {}
    if tables:
        for row in tables[0].xpath('./w:tr'):
            cells = row.xpath('./w:tc')
            if len(cells) >= 2:
                fields[text_of(cells[0])] = text_of(cells[-1])
    if not name or fields.get('发明名称') != name:
        errors.append('封面发明名称与第一部分应一致')
    if bit:
        missing = [key for key in BIT_COVER if key not in fields]
        if missing:
            errors.append('封面基本信息表缺少 ' + '、'.join(missing))
    protections = paragraphs[indices[5] + 1:indices[6]]
    required = next((i for i, text in enumerate(protections) if '必要技术特征' in text), -1)
    preferred = next((i for i, text in enumerate(protections) if '优选' in text and '特征' in text), -1)
    if required < 0 or preferred <= required:
        errors.append('第六部分须先写必要技术特征，再单列优选技术特征')
    annex = paragraphs[indices[-1] + 1:]
    for label, pattern in (('英文缩写中英文全称对照表', '缩写.*(?:全称|对照)'),
                           ('核心数学符号与量纲表', '符号.*(?:量纲|单位)')):
        if not any(re.search(pattern, text) for text in annex):
            errors.append('第九部分缺少 ' + label)


def check_bit_layout(document, errors):
    different_even = document.settings.odd_and_even_pages_header_footer
    for index, section in enumerate(document.sections, 1):
        parts = [('默认', section.header, section.footer)]
        if section.different_first_page_header_footer:
            parts.append(('首页', section.first_page_header, section.first_page_footer))
        if different_even:
            parts.append(('偶数页', section.even_page_header, section.even_page_footer))
        for label, header, footer in parts:
            words = text_of(header._element).casefold()
            if any(token.casefold() not in words for token in BIT_HEADER):
                errors.append(f'第 {index} 节{label}页眉缺少北京理工大学专利中心信息')
            for node in footer._element.xpath('.//w:p'):
                codes = ' '.join(node.xpath('.//w:instrText/text() | .//w:fldSimple/@w:instr'))
                p = Paragraph(node, document)
                alignment = p.alignment
                if alignment is None:
                    alignment = p.style.paragraph_format.alignment
                if re.search(r'\bPAGE\b', codes, re.I) and alignment == WD_ALIGN_PARAGRAPH.CENTER:
                    break
            else:
                errors.append(f'第 {index} 节{label}页脚缺少居中的 PAGE 字段')


def check_math(path, document, numbered, inline, errors):
    with ZipFile(path) as package:
        for name in package.namelist():
            if not re.fullmatch(r'word/(?:document|header\d+|footer\d+|footnotes|endnotes)\.xml', name):
                continue
            root = parse_xml(package.read(name))
            for index, node in enumerate(root.iter(qn('w:p')), 1):
                if RAW_MATH.search(text_of(node)):
                    errors.append(f'{name} 第 {index} 段含裸露数学标记')
                math_text = ''.join(text.text or '' for text in node.iter(qn('m:t')))
                if re.search(r'\\[a-zA-Z]{2,}|[_$]', math_text):
                    errors.append(f'{name} 第 {index} 段的原生公式含未转换标记')
    body = document.element.body
    seen = []
    standalone_objects = 0
    for index, node in enumerate(body.xpath('.//w:p'), 1):
        objects = node.xpath('./m:oMath | ./m:oMathPara/m:oMath')
        display = bool(node.xpath('./m:oMathPara'))
        label = EQUATION.fullmatch(text_of(node))
        tabs = node.xpath('./w:r/w:tab')
        if not display and not (objects and label and tabs):
            continue
        if len(objects) != 1 or not label or len(tabs) < 2 or not (
            node.xpath('./w:pPr/w:tabs/w:tab[@w:val="center"]') and
            node.xpath('./w:pPr/w:tabs/w:tab[@w:val="right"]')
        ):
            errors.append(f'正文第 {index} 段独立公式应居中排列，编号置于同一行右端')
        else:
            seen.append(int(label[1]))
        standalone_objects += len(objects)
    if seen != list(range(1, len(seen) + 1)):
        errors.append('独立公式编号须从 1 连续排列')
    if numbered is not None and len(seen) != numbered:
        errors.append(f'独立编号式实际 {len(seen)}，清单 {numbered}')
    actual_inline = len(body.xpath('.//m:oMath')) - standalone_objects
    if inline is not None and actual_inline != inline:
        errors.append(f'行内公式实际 {actual_inline}，清单 {inline}')


def check_figures(document, errors):
    body = document.element.body
    captions = {}
    pictures = body.xpath('.//w:p[.//w:drawing or .//w:pict]')
    if not pictures:
        errors.append('交底正文缺少实际嵌入的附图')
    checked = set()
    for index, node in enumerate(pictures, 1):
        next_node = node.getnext()
        match = CAPTION.match(text_of(next_node)) if next_node is not None and next_node.tag == qn('w:p') else None
        if not keeps_with_next(node) or not match:
            errors.append(f'第 {index} 个嵌图段落须与紧随其后的图注设置同页')
        if match:
            captions[next_node] = int(match[1])
        blips = node.xpath('.//a:blip')
        if not blips:
            errors.append(f'第 {index} 个嵌图段落缺少可检查的栅格图')
        for blip in blips:
            rid = blip.get(qn('r:embed'))
            if rid not in document.part.related_parts:
                errors.append(f'第 {index} 个嵌图使用了外链或无效关系')
                continue
            if rid in checked:
                continue
            checked.add(rid)
            try:
                with Image.open(BytesIO(document.part.related_parts[rid].blob)) as image:
                    dpi = image.info.get('dpi', ())
                    if len(dpi) != 2 or any(abs(value - 300) > 1 for value in dpi):
                        errors.append(f'第 {index} 个嵌图没有 300 DPI 元数据')
                    colors = image.convert('RGBA').getcolors(maxcolors=2)
                    palette = {(0, 0, 0, 255), (255, 255, 255, 255)}
                    if not colors or {color for _, color in colors} != palette:
                        errors.append(f'第 {index} 个嵌图须包含黑线和白底，且无灰阶、彩色或透明像素')
            except (OSError, ValueError) as error:
                errors.append(f'第 {index} 个嵌图无法检查：{error}')
    first = dict.fromkeys(int(match) for node in body.xpath('.//w:p')
                          if node not in captions for match in FIGURE.findall(text_of(node)))
    expected = list(range(1, len(pictures) + 1))
    if list(captions.values()) != expected:
        errors.append('附图题注须按图 1 到图 N 连续且唯一')
    if list(first) != expected:
        errors.append(f'正文首次引用图号次序 {list(first)}，应为 {expected}')


def check_tables(document, errors):
    for index, table in enumerate(document.element.body.xpath('.//w:tbl'), 1):
        rows = table.xpath('./w:tr')
        for number, row in enumerate(rows, 1):
            header = number == 1 or bool(row.xpath(
                './w:trPr/w:tblHeader[not(@w:val="false" or @w:val="0" or @w:val="off")]'
            ))
            if len(rows) > 8 and not header:
                continue
            if not row.xpath('./w:trPr/w:cantSplit[not(@w:val="false" or @w:val="0" or @w:val="off")]'):
                errors.append(f'表 {index} 第 {number} 行须禁止拆行分页')
            if number < len(rows) and not all(
                keeps_with_next(node) for node in row.xpath('./w:tc/w:p')
            ):
                errors.append(f'表 {index} 第 {number} 行缺少应有的同页设置')


def audit(path, *, bit=False, numbered=None, inline=None):
    document = Document(path)
    errors = []
    check_chapters(document, bit, errors)
    if bit:
        check_bit_layout(document, errors)
    check_math(path, document, numbered, inline, errors)
    check_figures(document, errors)
    check_tables(document, errors)
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    parser.add_argument('--bit', action='store_true', help='核对北理工专利中心页眉、页脚及封面')
    parser.add_argument('--numbered', type=int, help='正文独立编号式的清单数量')
    parser.add_argument('--inline', type=int, help='正文含表格行内公式的清单数量')
    args = parser.parse_args()
    errors = audit(args.path, bit=args.bit, numbered=args.numbered, inline=args.inline)
    if errors:
        for error in errors:
            print(error)
    else:
        print('DOCX 结构检查通过')
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
