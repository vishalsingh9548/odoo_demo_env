/** @odoo-module **/
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Component, onWillStart, useState } from "@odoo/owl";

export class AccelDashboard extends Component {
    static template = "accel_uav_demo.Dashboard";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        const ctx = (this.props.action && this.props.action.context) || {};
        this.key = ctx.dashboard_key || (this.props.action && this.props.action.params && this.props.action.params.dashboard_key) || "mgmt";
        // R&D spend builds up slowly, so that dashboard opens on the whole year; the others open on the current month
        const defaultPeriod = { rnd: "year" }[this.key] || "month";
        this.state = useState({ loading: true, data: null, period: defaultPeriod, mine: false, error: false });
        this.periods = [
            ["month", "This month"],
            ["quarter", "Quarter"],
            ["year", "Year"],
            ["all", "All time"],
        ];
        onWillStart(() => this.load());
    }

    async load() {
        this.state.loading = true;
        try {
            this.state.data = await this.orm.call("accel.dashboard", "get_data", [this.key], {
                period: this.state.period,
                mine: this.state.mine,
            });
        } catch (e) {
            this.state.error = true;
            throw e;
        }
        this.state.loading = false;
    }

    async setPeriod(p) {
        this.state.period = p;
        await this.load();
    }

    async toggleMine(v) {
        this.state.mine = v;
        await this.load();
    }

    open(act) {
        if (act) {
            this.action.doAction(act);
        }
    }

    basis(block) {
        return `${block.weight || 1} 1 ${Math.max((block.weight || 1) * 4.2, 14)}rem`;
    }
}

registry.category("actions").add("accel_uav_demo.dashboard", AccelDashboard);
