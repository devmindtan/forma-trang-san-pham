// Hàm Vercel: đánh dấu đã có / chưa có một dòng trong bảng linh kiện, ghi thẳng lên GitHub.
// Biến môi trường trên Vercel: GH_TOKEN (fine-grained, Contents: Read and write cho repo firmware + repo trang),
// MAT_KHAU (mật khẩu chung). Chỉ cho sửa các file có trong cho-phep.json (do tao_trang.py sinh ra).
const crypto = require("crypto");
const CHO_PHEP = require("./cho-phep.json");
const TRANG = "devmindtan/forma-trang-san-pham";

const gh = (url, opt = {}) => fetch(`https://api.github.com${url}`, {
  ...opt,
  headers: { Authorization: `Bearer ${process.env.GH_TOKEN}`, Accept: "application/vnd.github+json",
             "User-Agent": "forma-trang-san-pham", ...(opt.headers || {}) },
});

function dungMatKhau(mk) {
  const a = crypto.createHash("sha256").update(String(mk || "")).digest();
  const b = crypto.createHash("sha256").update(String(process.env.MAT_KHAU || "")).digest();
  return !!process.env.MAT_KHAU && crypto.timingSafeEqual(a, b);
}

function doi(md, so, co) {
  let thay = false;
  const ra = md.replace(new RegExp(`^\\| ${so} \\| (✅|☐) \\|`, "m"), () => { thay = true; return `| ${so} | ${co ? "✅" : "☐"} |`; });
  if (!thay) return null;
  const da = (ra.match(/^\| \d+ \| ✅ \|/gm) || []).length;
  const tong = (ra.match(/^\| \d+ \| (✅|☐) \|/gm) || []).length;
  return ra.replace(/(\*\*Tiến độ:\*\* đã có )\d+ \/ \d+/, `$1${da} / ${tong}`);
}

module.exports = async (req, res) => {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  if (req.method === "OPTIONS") return res.status(204).end();
  if (req.method !== "POST") return res.status(405).json({ loi: "Chỉ nhận POST" });
  const { repo, nhanh, file, so, co, matKhau } = req.body || {};
  if (!dungMatKhau(matKhau)) return res.status(401).json({ loi: "Sai mật khẩu" });
  if (!CHO_PHEP.some((c) => c.repo === repo && c.nhanh === nhanh && c.file === file)) return res.status(403).json({ loi: "File không được phép sửa" });
  if (!Number.isInteger(so) || so < 1 || so > 999) return res.status(400).json({ loi: "Số thứ tự sai" });
  for (let lan = 0; lan < 3; lan++) {
    const r = await gh(`/repos/${repo}/contents/${file}?ref=${encodeURIComponent(nhanh)}`);
    if (!r.ok) return res.status(502).json({ loi: `Không đọc được file (${r.status})` });
    const f = await r.json();
    const cu = Buffer.from(f.content, "base64").toString("utf8");
    const moi = doi(cu, so, !!co);
    if (moi === null) return res.status(404).json({ loi: `Không thấy dòng số ${so}` });
    if (moi === cu) return res.json({ ok: true, khongDoi: true });
    const w = await gh(`/repos/${repo}/contents/${file}`, {
      method: "PUT",
      body: JSON.stringify({ branch: nhanh, sha: f.sha, content: Buffer.from(moi).toString("base64"),
                             message: `Linh kiện: đánh dấu #${so} ${co ? "đã có" : "chưa có"} (tích trên web)` }),
    });
    if (w.status === 409 || w.status === 422) continue;   // có người vừa sửa cùng lúc → đọc lại
    if (!w.ok) return res.status(502).json({ loi: `Không ghi được (${w.status})` });
    await gh(`/repos/${TRANG}/dispatches`, { method: "POST", body: JSON.stringify({ event_type: "cap-nhat" }) });
    return res.json({ ok: true });
  }
  return res.status(409).json({ loi: "Đang có người sửa cùng lúc, thử lại" });
};
