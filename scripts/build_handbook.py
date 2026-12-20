"""核对文件用途清单，更新学习手册附录并生成可离线阅读、打印的单文件网页。"""
import base64
import html
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gaussian_lab import __version__
from scripts.check_docs import application_source_names, refresh_source_links

DOCS = ROOT / 'docs'
MANUAL = DOCS / '项目学习手册.md'
KERNEL_GUIDE = DOCS / '软件内核计算说明.md'


def inventory():
    """每个受版本管理的文件都必须有明确用途，新文件没有说明时直接报错。"""
    roles = json.loads((DOCS / 'file-roles.json').read_text(encoding='utf-8-sig'))
    # 开发时包括已登记但尚未提交的文件。源码附件没有 Git 时使用随附清单。
    names = set(application_source_names(ROOT))
    names.update(name for name in roles if (ROOT/name).is_file())
    rows = []
    for name in sorted(names):
        if name in roles:
            purpose = roles[name]
        elif name.startswith('docs/assets/'):
            stem = Path(name).stem
            case = {'focus':'单透镜聚焦', 'expander':'双透镜扩束', 'diffraction':'光阑衍射'}[stem.split('-')[0]]
            purpose = case + ('预置项目输入参数，采用国际单位制。' if name.endswith('.json') else
                              '历史三维场景截图，用于追溯渲染结果。' if '-scene' in name else
                              '历史应用界面截图，用于追溯界面与数值展示。')
        elif name.startswith('.idea/'):
            purpose = {'inspectionProfiles/Project_Default.xml':'本机代码检查配置，包含检查工具与忽略包规则。',
                       'inspectionProfiles/profiles_settings.xml':'本机代码检查方案的启用设置。',
                       'modules.xml':'本机项目模块列表及模块文件引用。',
                       'vcs.xml':'本机集成开发环境的 Git 目录映射。',
                       '.gitignore':'本机集成开发环境生成文件的忽略规则。'}.get(name[6:],
                       '本机 Python 模块与解释器配置，不参与业务计算和发行运行。')
        else:
            raise ValueError('缺少文件用途说明：' + name)
        rows.append({'path':name, 'purpose':purpose, 'optional_local':name.startswith('.idea/')})
    (DOCS / 'file-inventory.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return rows


def build():
    rows = inventory()
    text = MANUAL.read_text(encoding='utf-8')
    table = '| 文件 | 作用 |\n| --- | --- |\n' + '\n'.join(
        f"| `{row['path']}` | {row['purpose']} |" for row in rows)
    text = re.sub(r'<!-- FILE_INDEX_START -->.*?<!-- FILE_INDEX_END -->',
                  '<!-- FILE_INDEX_START -->\n'+table+'\n<!-- FILE_INDEX_END -->', text, flags=re.S)
    MANUAL.write_text(text, encoding='utf-8')
    md = MarkdownIt('commonmark', {'html':True}).enable('table')
    # 纸面手册保留独立 Markdown 入口，离线网页将计算说明与插图一起嵌入。
    kernel = refresh_source_links(ROOT, KERNEL_GUIDE.read_text(encoding='utf-8'))
    KERNEL_GUIDE.write_text(kernel,encoding="utf8")
    # 由同一份操作指南生成离线入口，脚本禁用时锚点和全部正文依然可用。
    guide = (DOCS/"USER_GUIDE.md").read_text(encoding="utf-8")
    documents = [(guide,"operation","操作指南"),(text,"learning","项目学习手册"),
                 (kernel,"kernel-calculation","软件内核计算说明")]
    internal = {"USER_GUIDE.md":"operation", MANUAL.name:"learning", KERNEL_GUIDE.name:"kernel-calculation",
                "项目学习手册.html":"quick-start"}
    toc, sections = [], []
    for contents,first,title in documents:
        for name,anchor in internal.items():
            contents = contents.replace(f"]({name})",f"](#{anchor})")
        tokens = md.parse(contents)
        for i,token in enumerate(tokens):
            if token.type not in ("heading_open","heading_close"):
                continue
            original = token.tag
            token.tag = "h" + str(min(6,int(original[1])+1))
            if token.type == "heading_close" or token.tag not in ("h2","h3","h4"):
                continue
            heading = title if original == "h1" else tokens[i+1].content
            anchor = first if original == "h1" else "section-" + str(len(toc)+1)
            token.attrSet("id",anchor)
            toc.append((anchor,heading,token.tag))
        sections.append(md.renderer.render(tokens,md.options,{}))
    body = "\n".join(sections).replace("<table>",'<div class="table-wrap"><table>').replace("</table>","</table></div>")
    # 分享阅读版时不依赖图片目录。只嵌入项目 docs 目录内的图片。
    def embed(match):
        path = (DOCS/unquote(match.group(1))).resolve()
        if not path.is_relative_to(DOCS.resolve()) or path.suffix.lower() not in (".svg",".png"):
            raise ValueError(f"离线插图路径不允许 {match.group(1)}")
        mime = "image/svg+xml" if path.suffix.lower()==".svg" else "image/png"
        return 'src="data:'+mime+';base64,'+base64.b64encode(path.read_bytes()).decode()+'"'

    body = re.sub(r'src="([^"]+)"', embed, body)
    links = "".join(f'<a class="{level}" href="#{anchor}">{html.escape(name)}</a>' for anchor,name,level in toc)
    template = (ROOT/"scripts/handbook-template.html").read_text(encoding="utf8")
    page = template.replace("@@VERSION@@","V"+__version__).replace("@@LINKS@@",links).replace("@@BODY@@",body)
    (DOCS / '项目学习手册.html').write_text(page, encoding='utf-8')
    print(f'已生成离线手册，覆盖 {len(rows)} 个文件、{len(toc)} 个导航条目。')


if __name__ == '__main__':
    build()
