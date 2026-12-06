/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { NavBar } from "@web/webclient/navbar/navbar";
import { WebClient } from "@web/webclient/webclient";
import { appIconSrc } from "./app_icon";
import { RbSidebar } from "./sidebar";

// Daftarkan sidebar sebagai komponen WebClient (dipakai template sidebar.xml).
patch(WebClient, {
    components: { ...WebClient.components, RbSidebar },
});

// Judul tab browser: "RuangIn" menggantikan "Odoo".
patch(WebClient.prototype, {
    setup() {
        super.setup(...arguments);
        this.title.setParts({ zopenerp: "RuangIn" });
    },
});

// Menu aplikasi (kotak kecil di navbar) butuh ikon tiap aplikasi.
patch(NavBar.prototype, {
    appIconSrc(app) {
        return appIconSrc(app);
    },
});