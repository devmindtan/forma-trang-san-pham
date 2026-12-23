#!/usr/bin/env python3
"""Tạo trang tổng hợp cho từng sản phẩm từ repo thiết kế (forma-designs) và repo firmware.

  python3 tao_trang.py            → _site/index.html + _site/<slug>/index.html
Mỗi sản phẩm: một file san-pham/<slug>.toml (mẫu: mau/san-pham-moi.toml).
Repo nguồn được clone (chỉ lịch sử, không tải file lớn) vào .nguon/ rồi đọc bằng git.
"""
import json, shutil, struct
import datetime as dt
import html
import pathlib
import re
import string
import subprocess
import tomllib

import markdown

GOC = pathlib.Path(__file__).resolve().parent
NGUON = GOC / ".nguon"
RA = GOC / "_site"
SO_NGAY = 90          # thay đổi trong bao nhiêu ngày gần nhất
TOI_DA = 60           # tối đa bao nhiêu dòng trên dòng thời gian


def git(repo_dir, *args):
    return subprocess.run(["git", "-C", str(repo_dir), *args], check=True,
                          capture_output=True, text=True).stdout


def lay_repo(repo, nhanh):
    """Clone/fetch repo GitHub public vào .nguon/; trả về thư mục."""
    d = NGUON / repo.replace("/", "__")
    if not d.exists():
        NGUON.mkdir(exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--filter=blob:none", "--no-checkout",
                        f"https://github.com/{repo}.git", str(d)], check=True)
    git(d, "fetch", "-q", "origin", nhanh)
    SHA[(repo, nhanh)] = git(d, "rev-parse", f"origin/{nhanh}").strip()
    return d


def doc(d, nhanh, path):
    try:
        return git(d, "show", f"origin/{nhanh}:{path}")
    except subprocess.CalledProcessError:
        return ""


def ls(d, nhanh, path):
    try:
        return [l for l in git(d, "ls-tree", "--name-only", f"origin/{nhanh}", path + "/").splitlines()]
    except subprocess.CalledProcessError:
        return []


def commits(d, nhanh, repo, path=None, loai=""):
    since = (dt.date.today() - dt.timedelta(days=SO_NGAY)).isoformat()
    args = ["log", f"origin/{nhanh}", f"--since={since}", "--date=iso-strict", "--format=%H%x1f%ad%x1f%s"]
    if path:
        args += ["--", path]
    out = []
    for line in git(d, *args).splitlines():
        h, ngay, msg = line.split("\x1f")
        out.append(dict(hash=h, ngay=dt.datetime.fromisoformat(ngay), msg=msg, loai=loai,
                        url=f"https://github.com/{repo}/commit/{h}"))
    return out


def md(text, repo=None, nhanh=None, thu_muc=None):
    """Markdown → HTML. Có repo: đổi link tương đối thành link GitHub (ảnh → raw, file khác → blob/tree)."""
    if repo:
        def doi(m):
            anh, chu, dich = m.group(1), m.group(2), m.group(3)
            if re.match(r"(https?:|#|mailto:)", dich):
                return m.group(0)
            path = str(pathlib.PurePosixPath(thu_muc, dich))
            while "/../" in path:
                path = re.sub(r"[^/]+/\.\./", "", path, count=1)
            url = raw(repo, nhanh, path) if anh else gh(repo, nhanh, path, "blob" if "." in path.split("/")[-1] else "tree")
            return f"{anh}[{chu}]({url})"
        text = re.sub(r"(!?)\[([^\]]*)\]\(([^)\s]+)\)", doi, text)
    return markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])


def ls_r(d, nhanh, path):
    """Mọi file dưới path: [(đường dẫn, byte)]."""
    try:
        out = git(d, "ls-tree", "-r", "-l", f"origin/{nhanh}", path + "/")
    except subprocess.CalledProcessError:
        return []
    res = []
    for line in out.splitlines():
        meta, p = line.split("\t", 1)
        res.append((p, int(meta.split()[3])))
    return res


TU_DIEN = tomllib.loads((GOC / "mau/tu-dien.toml").read_text())["cum"]
CHUA_DICH = set()
CHO_PHEP = []


def viet_hoa_html(h, slug):
    """Trong HTML tài liệu: đổi mã bộ phận (vd ga_hong_trai, `ma_dui`) sang tiếng Việt; ô bảng bắt đầu bằng mã
    một từ (vd than) cũng đổi. Không đụng đường dẫn/tên file (có / hoặc .)."""
    def doi(m):
        return ten_viet(m.group(1) + ".x", slug, hoa=False)
    h = re.sub(r"(?<![\w/.\-])([a-z][a-z0-9]*(?:_[a-z0-9]+)+)(?![\w/.\-])", doi, h)
    h = re.sub(r"<code>([^<]*[^\w<]?)</code>", lambda m: m.group(1) if re.fullmatch(r"[\wÀ-ỹ ]+", m.group(1)) else m.group(0), h)

    def o(m):
        k = m.group(2)
        return m.group(1) + (TU_DIEN[k][:1].upper() + TU_DIEN[k][1:] if k in TU_DIEN else k) + m.group(3)
    return re.sub(r"(<td>)([a-z]+)((?:\s|\(|</td>))", o, h)


def ten_viet(path, slug, hoa=True):
    """Tên file → tên tiếng Việt có dấu (quy tắc trang: không hiện kiểu cang_chan_*)."""
    ten = path.split("/")[-1]
    stem, _, duoi = ten.rpartition(".")
    if duoi == "forma":
        return "Mã nguồn mô hình (Forma)"
    sp = slug.replace("-", "_")
    if stem == sp:
        return "Mô hình " + TU_DIEN.get(sp, sp)
    stem = re.sub(rf"^{sp}_", "", stem)
    stem = re.sub(r"^\d+_", "", stem)
    tok, ra, i = stem.split("_"), [], 0
    while i < len(tok):
        for j in range(len(tok), i, -1):
            k = "_".join(tok[i:j])
            if k in TU_DIEN:
                ra.append(TU_DIEN[k]); i = j; break
        else:
            CHUA_DICH.add(tok[i]); ra.append(tok[i]); i += 1
    t = " ".join(ra)
    return t[:1].upper() + t[1:] if hoa else t


def ten_ban_va(dau, slug):
    """'2026-12-22 · robot-nhen v1.1.0' / 'robot-nhen v1.0.1 (2026-12-22)' → 'v1.1.0 — 22/12/2026'."""
    v = re.search(r"v[\d.]+", dau)
    d = re.search(r"(\d{4})-(\d{2})-(\d{2})", dau)
    return (v.group(0) if v else dau.replace(slug, "").strip(" ·")) + (f" — {d[3]}/{d[2]}/{d[1]}" if d else "")


def co(n):
    return f"{n / 1e6:.1f} MB" if n >= 1e6 else f"{n / 1e3:.0f} KB"


def gh(repo, nhanh, path, kieu="tree"):
    return f"https://github.com/{repo}/{kieu}/{nhanh}/{path}"


SHA = {}   # (repo, nhánh) → commit lúc tạo trang: ảnh trỏ theo commit nên không bị cache ảnh cũ


def raw(repo, nhanh, path):
    return f"https://raw.githubusercontent.com/{repo}/{SHA.get((repo, nhanh), nhanh)}/{path}"


def muc(text, ten):
    """Lấy nội dung một mục '## ten' trong markdown."""
    m = re.search(rf"^##+\s*{re.escape(ten)}\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    return m.group(1).strip() if m else ""


def e(s):
    return html.escape(str(s))


def tao_san_pham(cfg):
    tk = cfg["thiet_ke"]
    d = lay_repo(tk["repo"], tk["nhanh"])
    goc = tk["thu_muc"]
    readme = doc(d, tk["nhanh"], f"{goc}/README.md")
    changelog = doc(d, tk["nhanh"], f"{goc}/CHANGELOG.md")

    # --- tóm tắt từ README thiết kế ---
    m = re.search(r"Phiên bản hiện hành:\*\*\s*(v[\d.]+)\s*\(([^)]*)\)\s*(.*)", readme)
    phien_ban, ngay_pb, ghi_chu_pb = (m.group(1), m.group(2), m.group(3).strip(" —-")) if m else ("—", "", "")
    ghi_chu_pb = re.sub(r"`[^`]*`,?\s*", "", ghi_chu_pb).strip(" ,—-")
    doan = [p.strip() for p in re.split(r"\n\s*\n", readme) if p.strip()]
    mo_ta = next((p for p in doan if not p.startswith(("#", "-", "|", "```"))), "")
    tieu_de = re.sub(r"^#\s*", "", readme.splitlines()[0]) if readme else cfg["ten"]
    tieu_de = re.sub(rf"^{re.escape(cfg['slug'])}\s*[—-]\s*", "", tieu_de)
    tieu_de = tieu_de[:1].upper() + tieu_de[1:]
    ngay_pb = re.sub(r"(\d{4})-(\d{2})-(\d{2})", r"\3/\2/\1", ngay_pb)

    # --- các bản phát hành ---
    rel = f"{goc}/releases"
    ban = sorted([p.split("/")[-1] for p in ls(d, tk["nhanh"], rel)],
                 key=lambda v: [int(x) for x in re.findall(r"\d+", v)], reverse=True)
    anh = []
    if ban:
        anh = [p for p in ls(d, tk["nhanh"], f"{rel}/{ban[0]}/images") if p.endswith((".png", ".jpg"))]

    # CHANGELOG: tách theo '## '
    cac_muc = re.split(r"^## ", changelog, flags=re.M)[1:]
    pb_html = []
    for i, khoi in enumerate(cac_muc):
        dau, _, than = khoi.partition("\n")
        mv = re.match(r"(v[\d.]+)", dau.strip())
        links = ""
        if mv and mv.group(1) in ban:
            v = mv.group(1)
            links = (f'<div class="links"><a href="{gh(tk["repo"], tk["nhanh"], f"{rel}/{v}/print")}">File in (STL/3MF)</a>'
                     f'<a href="{gh(tk["repo"], tk["nhanh"], f"{rel}/{v}/cad")}">CAD (STEP/GLB)</a>'
                     f'<a href="{gh(tk["repo"], tk["nhanh"], f"{rel}/{v}/images")}">Ảnh</a>'
                     f'<a href="{gh(tk["repo"], tk["nhanh"], f"{rel}/{v}/README.md", "blob")}">README bản này</a></div>')
        moi = ' <span class="badge moi">hiện hành</span>' if mv and mv.group(1) == phien_ban else ""
        chi_tiet = ""
        if mv and mv.group(1) in ban:
            v = mv.group(1)
            files = ls_r(d, tk["nhanh"], f"{rel}/{v}")
            imgs = [p for p, _ in files if "/images/" in p and p.endswith((".png", ".jpg"))]
            chi_tiet += '<h4>Ảnh</h4><div class="anh">' + "".join(
                f'<a href="{raw(tk["repo"], tk["nhanh"], p)}"><img loading="lazy" src="{raw(tk["repo"], tk["nhanh"], p)}" '
                f'alt=""><span>{e(ten_viet(p, cfg["slug"]))}</span></a>' for p in imgs) + "</div>"
            rr = doc(d, tk["nhanh"], f"{rel}/{v}/README.md")
            if rr:
                chi_tiet += (f'<details class="con"><summary>README bản {v}: linh kiện, lắp ráp, thông số</summary>'
                             f'<div class="md">{viet_hoa_html(md(rr, tk["repo"], tk["nhanh"], f"{rel}/{v}"), cfg["slug"])}</div></details>')
            nhom = {}
            for p, n in files:
                if p.endswith("README.md") or "/images/" in p:
                    continue
                nhom.setdefault(p.split(f"{rel}/{v}/", 1)[1].rsplit("/", 1)[0], []).append((p, n))
            ten_nhom = {"print/stl": "File in STL", "print/3mf": "File in 3MF", "cad": "CAD (STEP, GLB)", "source": "Mã nguồn thiết kế"}
            chi_tiet += f'<details class="con"><summary>Tất cả file ({sum(len(x) for x in nhom.values())})</summary>'
            for k in sorted(nhom):
                chi_tiet += f'<h4>{e(ten_nhom.get(k, k))}</h4><ul class="files">' + "".join(
                    f'<li><a href="{raw(tk["repo"], tk["nhanh"], p)}" download>{e(ten_viet(p, cfg["slug"]))}</a> '
                    f'<span>{co(n)} · {e(p.split("/")[-1])}</span></li>'
                    for p, n in nhom[k]) + "</ul>"
            chi_tiet += "</details>"
        pb_html.append(f'<details class="pb"{" open" if i == 0 else ""}><summary><b>{e(dau.strip())}</b>{moi}</summary>'
                       f'{links}<div class="md">{viet_hoa_html(md(than, tk["repo"], tk["nhanh"], goc), cfg["slug"])}</div>{chi_tiet}</details>')

    # mô hình 3D lắp ráp của bản mới nhất
    glb = ""
    if ban:
        g = [p for p, _ in ls_r(d, tk["nhanh"], f"{rel}/{ban[0]}/cad") if p.endswith(".glb")]
        if g:
            url = raw(tk["repo"], tk["nhanh"], g[0])
            ten3d = {}
            try:
                bt = subprocess.run(["git", "-C", str(d), "show", f"origin/{tk['nhanh']}:{g[0]}"], capture_output=True, check=True).stdout
                n = struct.unpack("<I", bt[12:16])[0]
                for nd in json.loads(bt[20:20 + n]).get("nodes", []):
                    ten = nd.get("name", "")
                    so = re.search(r"_(\d+)$", ten)
                    goc_ten = re.sub(r"_\d+$", "", ten)
                    ten3d[goc_ten] = ten_viet(goc_ten + ".glb", cfg["slug"])
                    ten3d[ten] = ten3d[goc_ten] + (f" {so.group(1)}" if so else "")
            except Exception as ex:
                print("Không đọc được tên chi tiết trong GLB:", ex)
            glb = (f'<section id="mo-hinh"><h2>Mô hình 3D — {ban[0]}</h2>'
                   f'<p class="nho">Kéo chuột để xoay, cuộn để phóng to, chuột phải để dời. Bấm vào chi tiết để xem tên. '
                   f'<a href="{url}" download>Tải GLB</a></p>'
                   f'<script type="application/json" id="ten3d">{json.dumps(ten3d, ensure_ascii=False)}</script>'
                   f'<div id="xem3d" data-src="{url}">'
                   f'<div class="vung3d"><canvas></canvas><div class="tai">Đang tải mô hình 3D…</div>'
                   f'<div class="tt3d">Bấm vào một chi tiết để xem tên.</div>'
                   f'<div class="phim3d"><span>Điều khiển:</span>'
                   f'<button type="button" data-phim="q" title="Q">◀ Q</button><button type="button" data-phim="w" title="W">▲ W</button>'
                   f'<button type="button" data-phim="e" title="E">E ▶</button><button type="button" data-phim="a" title="A">⟲ A</button>'
                   f'<button type="button" data-phim="s" title="S">▼ S</button><button type="button" data-phim="d" title="D">D ⟳</button></div></div>'
                   f'<div class="bang3d">'
                   f'<label class="hang"><input type="checkbox" id="che-do-di"> <b>Cho robot đi bằng phím</b></label>'
                   f'<p class="nho">Rê chuột vào mô hình rồi giữ phím: W/S tiến lùi, A/D xoay trái phải, Q/E đi ngang (hoặc phím mũi tên). Dáng đi trot mô phỏng gần đúng, không phải firmware thật.</p>'
                   f'<div class="nut3d"><button type="button" id="ve-cho">Đưa robot về chỗ cũ</button></div>'
                   f'<label class="hang"><b>Tách rời</b> <input type="range" id="tach" min="0" max="100" value="0"></label>'
                   f'<label class="hang"><input type="checkbox" id="xuyen"> Vỏ trong suốt (xem bên trong)</label>'
                   f'<div class="nut3d"><button type="button" id="an-vo">Ẩn vỏ</button><button type="button" id="hien-het">Hiện tất cả</button></div>'
                   f'<b>Chi tiết</b> <span class="nho">(bỏ chọn để ẩn, rê chuột để tô sáng)</span><div id="ds-phan"></div>'
                   f'</div></div></section>')

    # README thiết kế đầy đủ (bỏ dòng tiêu đề)
    thiet_ke = (f'<section id="thiet-ke"><h2>Tài liệu thiết kế</h2><p class="nho">Nguồn: '
                f'<a href="{gh(tk["repo"], tk["nhanh"], f"{goc}/README.md", "blob")}">{e(goc)}/README.md</a></p>'
                f'<div class="md">{viet_hoa_html(md(readme.split(chr(10), 1)[1] if readme else "", tk["repo"], tk["nhanh"], goc), cfg["slug"])}</div></section>')

    # bài học rút ra (knowledge/lessons-learned.md, các mục có tên sản phẩm)
    bh = doc(d, tk["nhanh"], "knowledge/lessons-learned.md")
    cac_bh = [k for k in re.split(r"^## ", bh, flags=re.M)[1:] if cfg["slug"] in k.split("\n", 1)[0]]
    bai_hoc = ""
    if cac_bh:
        bai_hoc = ('<div id="bai-hoc" class="con">' + "".join(
            f'<details class="pb"><summary><b>Bản vá {e(ten_ban_va(k.split(chr(10), 1)[0], cfg["slug"]))}</b></summary>'
            f'<div class="md">{md(k.split(chr(10), 1)[1] if chr(10) in k else "")}</div></details>' for k in cac_bh) + "</div>")

    dong = commits(d, tk["nhanh"], tk["repo"], goc, "Thiết kế")
    links_dau = [("Thiết kế 3D", gh(tk["repo"], tk["nhanh"], goc))]
    if ban:
        links_dau.append((f"File in {ban[0]}", gh(tk["repo"], tk["nhanh"], f"{rel}/{ban[0]}/print")))

    # --- firmware ---
    fw_html, viec_cho, linh_kien, ke_hoach = "", "", "", ""
    fw = cfg.get("firmware")
    if fw:
        fd = lay_repo(fw["repo"], fw["nhanh"])
        dong += commits(fd, fw["nhanh"], fw["repo"], None, "Firmware")
        fw_readme = doc(fd, fw["nhanh"], "README.md")
        trang_thai = "".join(
            f'<li class="{"xong" if x.lower() == "x" else "chua"}">{"✓" if x.lower() == "x" else "○"} {e(t)}</li>'
            for x, t in re.findall(r"^- \[( |x|X)\] (.+)$", fw_readme, re.M))
        def cac_tl(ds, mo_dau=True):
            return "".join(
                f'<details class="pb tl-doc"{" open" if i == 0 and mo_dau else ""}><summary><b>{e(t["ten"])}</b></summary>'
                f'<p class="nho">Nguồn: <a href="{gh(fw["repo"], fw["nhanh"], t["file"], "blob")}">{e(t["file"])}</a></p>'
                f'<div class="md">{viet_hoa_html(md(re.sub(r"^#[^#].*\n", "", doc(fd, fw["nhanh"], t["file"]), count=1), fw["repo"], fw["nhanh"], t["file"].rsplit("/", 1)[0]), cfg["slug"])}</div></details>'
                for i, t in enumerate(ds))
        tl = cac_tl(fw.get("tai_lieu", []))
        if fw.get("linh_kien"):
            t = fw["linh_kien"]
            CHO_PHEP.append({"repo": fw["repo"], "nhanh": fw["nhanh"], "file": t["file"]})
            bang = viet_hoa_html(md(re.sub(r"^#[^#].*\n", "", doc(fd, fw["nhanh"], t["file"]), count=1), fw["repo"], fw["nhanh"], t["file"].rsplit("/", 1)[0]), cfg["slug"])
            bang = re.sub(r'<td>(\d+)</td>\s*<td style="text-align: center;">(✅|☐)</td>',
                          lambda m: f'<td>{m.group(1)}</td><td class="o-tich"><input type="checkbox" class="tich" data-so="{m.group(1)}"'
                                    f'{" checked" if m.group(2) == "✅" else ""} title="Bấm để đánh dấu đã có / chưa có"></td>', bang)
            linh_kien = (f'<section id="linh-kien" data-repo="{e(fw["repo"])}" data-nhanh="{e(fw["nhanh"])}" data-file="{e(t["file"])}"><h2>Linh kiện cần mua</h2>'
                         f'<p class="nho">Nguồn: <a href="{gh(fw["repo"], fw["nhanh"], t["file"], "blob")}">{e(t["file"])}</a>. '
                         f'Bấm ô ở cột <b>Có</b> để đánh dấu (cần mật khẩu, ghi thẳng lên GitHub).</p>'
                         f'<p class="tich-tt nho" aria-live="polite"></p>'
                         f'<div class="md">{bang}</div></section>')
        if fw.get("ke_hoach"):
            ke_hoach = f'<section id="ke-hoach"><h2>Kế hoạch thực hiện</h2>{cac_tl(fw["ke_hoach"])}</section>'
        sd = "".join(f'<a href="{gh(fw["repo"], fw["nhanh"], p, "blob")}"><img loading="lazy" src="{raw(fw["repo"], fw["nhanh"], p)}" '
                     f'alt="{e(p)}"></a>' for p in fw.get("so_do", []))
        fw_html = (f'<section id="firmware"><h2>Mạch &amp; firmware</h2>'
                   f'<p><a href="https://github.com/{fw["repo"]}">github.com/{e(fw["repo"])}</a></p>'
                   f'<ul class="tt">{trang_thai}</ul><div class="so-do">{sd}</div><h3>Tài liệu</h3>{tl}</section>')
        links_dau.append(("Firmware", f"https://github.com/{fw['repo']}"))
        if fw.get("viec_cho"):
            vc = fw["viec_cho"]
            nd = muc(doc(fd, fw["nhanh"], vc["file"]), vc["muc"])
            if nd:
                viec_cho = (f'<section id="cho"><h2>Việc còn chờ</h2><div class="md">{md(nd)}</div>'
                            f'<p class="nho">Nguồn: <a href="{gh(fw["repo"], fw["nhanh"], vc["file"], "blob")}">{e(vc["file"])}</a></p></section>')

    # --- dòng thời gian gộp ---
    dong.sort(key=lambda c: c["ngay"], reverse=True)
    tl_html, ngay_truoc = [], None
    for i, c in enumerate(dong[:TOI_DA]):
        if i == 15:
            tl_html.append('</ul><details class="them"><summary>Xem thêm các thay đổi cũ hơn</summary><ul class="tl">')
            ngay_truoc = None
        ngay = c["ngay"].astimezone(dt.timezone(dt.timedelta(hours=7))).date()
        if ngay != ngay_truoc:
            tl_html.append(f'<li class="ngay">{ngay.strftime("%d/%m/%Y")}</li>')
            ngay_truoc = ngay
        cls = "tk" if c["loai"] == "Thiết kế" else "fw"
        tl_html.append(f'<li><span class="badge {cls}">{c["loai"]}</span> '
                       f'<a href="{c["url"]}">{e(re.sub(rf"^{re.escape(cfg['slug'])}:" + r"\s*", "", c["msg"]))}</a> <code>{c["hash"][:7]}</code></li>')

    anh_html = "".join(f'<a href="{raw(tk["repo"], tk["nhanh"], p)}"><img loading="lazy" src="{raw(tk["repo"], tk["nhanh"], p)}" alt=""><span>{e(ten_viet(p, cfg["slug"]))}</span></a>'
                       for p in anh[:6])
    return dict(
        ten=e(cfg["ten"]), tieu_de=e(tieu_de), mo_ta=md(mo_ta), phien_ban=e(phien_ban), ngay_pb=e(ngay_pb),
        ghi_chu_pb=e(ghi_chu_pb), so_ban=len(ban),
        links="".join(f'<a class="nut" href="{u}">{e(t)}</a>' for t, u in links_dau),
        anh=anh_html, viec_cho=viec_cho, dong_thoi_gian="".join(tl_html) + ("</ul></details><ul>" if len(dong) > 15 else "") or "<li>Chưa có thay đổi.</li>",
        so_ngay=SO_NGAY, phien_ban_html="".join(pb_html), firmware=fw_html,
        mo_hinh=glb, thiet_ke=thiet_ke, bai_hoc=bai_hoc or '<div id="bai-hoc" class="con"><p>Chưa có bản vá.</p></div>',
        linh_kien=linh_kien, ke_hoach=ke_hoach,
        cap_nhat=dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).strftime("%H:%M %d/%m/%Y"),
        moi_nhat=dong[0]["ngay"].astimezone(dt.timezone(dt.timedelta(hours=7))).strftime("%d/%m/%Y") if dong else "—",
    )


def main():
    mau = string.Template((GOC / "mau/trang.html").read_text())
    mau_ds = string.Template((GOC / "mau/danh-sach.html").read_text())
    RA.mkdir(exist_ok=True)
    the = []
    for f in sorted((GOC / "san-pham").glob("*.toml")):
        cfg = tomllib.loads(f.read_text())
        v = tao_san_pham(cfg)
        out = RA / cfg["slug"]
        out.mkdir(exist_ok=True)
        (out / "index.html").write_text(mau.substitute(v))
        the.append(f'<a class="sp" href="{cfg["slug"]}/"><b>{v["ten"]}</b><span>Phiên bản {v["phien_ban"]} · '
                   f'thay đổi gần nhất {v["moi_nhat"]}</span></a>')
        print(f"_site/{cfg['slug']}/index.html")
    (RA / "index.html").write_text(mau_ds.substitute(
        danh_sach="".join(the), cap_nhat=dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).strftime("%H:%M %d/%m/%Y")))
    print("_site/index.html")
    shutil.copy(GOC / "mau/mo-hinh.js", RA / "mo-hinh.js")
    (RA / "api").mkdir(exist_ok=True)
    shutil.copy(GOC / "api/tich.js", RA / "api/tich.js")
    (RA / "api/cho-phep.json").write_text(json.dumps(CHO_PHEP, ensure_ascii=False))
    if CHUA_DICH:
        print("CẢNH BÁO — từ chưa có trong mau/tu-dien.toml:", ", ".join(sorted(CHUA_DICH)))


if __name__ == "__main__":
    main()
