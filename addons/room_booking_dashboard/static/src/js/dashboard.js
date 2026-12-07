/** @odoo-module **/

import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

export class RoomBookingDashboard extends Component {
    static template = "room_booking_dashboard.Dashboard";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({ period: "month", data: null, loading: true, refreshing: false, error: "" });
        onWillStart(() => this.load());
    }

    async load() {
        if (this.state.data) {
            this.state.refreshing = true;   // data lama tetap tampil (redup) selama memuat
        } else {
            this.state.loading = true;
        }
        this.state.error = "";
        const period = this.state.period;
        try {
            const data = await this.orm.call("room.booking.board", "get_data", [period]);
            if (period === this.state.period) {   // abaikan jawaban lama kalau pengguna sudah pindah periode
                this.state.data = data;
            }
        } catch (error) {
            this.state.error =
                (error.data && error.data.message) || error.message || "Data dashboard tidak dapat dimuat.";
        } finally {
            this.state.loading = false;
            this.state.refreshing = false;
        }
    }

    async setPeriod(ev) {
        const period = ev.currentTarget.dataset.period;
        if (period === this.state.period) {
            return;
        }
        this.state.period = period;
        await this.load();
    }

    percent(value) {
        return value === null || value === undefined ? "-" : Math.round(value * 100) + "%";
    }

    openPending() {
        this.action.doAction("room_booking.room_booking_pending_server_action");
    }

    openBookings() {
        this.action.doAction("room_booking.room_booking_action");
    }


    barWidth(value, values) {
        const top = Math.max(0, ...values);
        if (!top || !value) {
            return 0;
        }
        return Math.max(2, Math.round((value / top) * 100));
    }

    roomWidth(room) {
        return this.barWidth(room.hours, this.state.data.rooms.map((item) => item.hours));
    }

        requesterWidth(row) {
        return this.barWidth(row.hours, this.state.data.requesters.map((item) => item.hours));
    }

    organizationWidth(row) {
        return this.barWidth(row.hours, this.state.data.organizations.map((item) => item.hours));
    }

    itemWidth(row) {
        return this.barWidth(row.loans, this.state.data.items.map((item) => item.loans));
    }

    formatLoans(value) {
        return value + " kali";
    }

    openMonthlyReport() {
        // Wizard laporan terbuka dengan periode yang sedang dipilih di dashboard.
        const period = this.state.data.period;
        this.action.doAction("room_booking_report.room_booking_monthly_wizard_action", {
            additionalContext: {
                default_date_from: period.date_from,
                default_date_to: period.date_to,
            },
        });
    }

    stateWidth(row) {
        return this.barWidth(row.count, this.state.data.states.map((item) => item.count));
    }

    formatHours(value) {
        return String(value).replace(".", ",") + " jam";
    }

    openBooking(ev) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "room.booking",
            res_id: Number(ev.currentTarget.dataset.id),
            views: [[false, "form"]],
            target: "current",
        });
    }
}

registry.category("actions").add("room_booking_dashboard.main", RoomBookingDashboard);