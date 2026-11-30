/** @odoo-module **/

/**
 * Ubah data ikon menu (base64 dari server) menjadi nilai untuk atribut src.
 * Mengembalikan teks kosong bila menu tidak punya ikon gambar.
 */
export function appIconSrc(app) {
    const data = app && app.webIconData;
    if (!data) {
        return "";
    }
    if (data.startsWith("data:image")) {
        return data;
    }
    let mime = app.webIconDataMimetype;
    if (!mime || !mime.startsWith("image/")) {
        // Base64 dari SVG selalu diawali "P" (dari "<svg").
        mime = data.startsWith("P") ? "image/svg+xml" : "image/png";
    }
    return `data:${mime};base64,${data.replace(/\s/g, "")}`;
}