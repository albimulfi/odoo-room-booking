/** @odoo-module **/

import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

export class RoomBookingDashboard extends Component {
    static template = "room_booking_dashboard.Dashboard";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({ period: "month", data: null, loading: true, error: "" });
        onWillStart(() => this.load());
    }

    async load() {
        this.state.loading = true;
        this.state.error = "";
        try {
            this.state.data = await this.orm.call("room.booking.board", "get_data", [this.state.period]);
        } catch (error) {
            this.state.error =
                (error.data && error.data.message) || error.message || "Data dashboard tidak dapat dimuat.";
        } finally {
            this.state.loading = false;
        }
    }

    percent(value) {
        return value === null || value === undefined ? "-" : Math.round(value * 100) + "%";
    }

    openPending() {
        this.action.doAction("room_booking.room_booking_pending_action");
    }

    openBookings() {
        this.action.doAction("room_booking.room_booking_action");
    }
}

registry.category("actions").add("room_booking_dashboard.main", RoomBookingDashboard);