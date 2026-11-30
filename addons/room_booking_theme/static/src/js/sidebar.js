/** @odoo-module **/

import { Component, useState } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { useBus, useService } from "@web/core/utils/hooks";
import { appIconSrc } from "./app_icon";

const STORAGE_KEY = "room_booking_theme.sidebar_collapsed";

function readCollapsed() {
    try {
        return browser.localStorage.getItem(STORAGE_KEY) === "1";
    } catch (e) {
        return false;
    }
}

function writeCollapsed(value) {
    try {
        browser.localStorage.setItem(STORAGE_KEY, value ? "1" : "0");
    } catch (e) {
        // Penyimpanan peramban tidak tersedia: abaikan, sidebar tetap berfungsi.
    }
}

/**
 * Sidebar kiri: satu baris per aplikasi (menu tingkat atas), lengkap dengan ikonnya.
 */
export class RbSidebar extends Component {
    static template = "room_booking_theme.Sidebar";
    static props = {};

    setup() {
        this.menuService = useService("menu");
        this.state = useState({ collapsed: readCollapsed() });
        // Menu aktif berubah -> gambar ulang supaya penanda "aktif" ikut pindah.
        useBus(this.env.bus, "MENUS:APP-CHANGED", () => this.render());
    }

    get apps() {
        return this.menuService.getApps();
    }

    get currentAppId() {
        const app = this.menuService.getCurrentApp();
        return app && app.id;
    }

    iconSrc(app) {
        return appIconSrc(app);
    }

    href(app) {
        const parts = [`menu_id=${app.id}`];
        if (app.actionID) {
            parts.push(`action=${app.actionID}`);
        }
        return "#" + parts.join("&");
    }

    onItemClick(ev, app) {
        if (ev.ctrlKey || ev.metaKey) {
            return; // biarkan peramban membuka tab baru
        }
        ev.preventDefault();
        this.menuService.selectMenu(app);
    }

    toggle() {
        this.state.collapsed = !this.state.collapsed;
        writeCollapsed(this.state.collapsed);
    }
}