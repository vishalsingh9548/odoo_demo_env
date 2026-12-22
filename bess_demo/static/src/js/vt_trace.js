/** @odoo-module **/
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Component, onWillStart, useState } from "@odoo/owl";

export class VtTrace extends Component {
    static template = "bess_demo.Trace";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        const ctx = (this.props.action && this.props.action.context) || {};
        this.state = useState({ query: "", suggestions: [], result: null, error: "", loading: false, tab: "auto" });
        this.timer = null;
        onWillStart(async () => {
            if (ctx.lot_id) {
                await this.traceById(ctx.lot_id);
            }
        });
    }

    async traceById(id) {
        this.state.loading = true;
        this.state.error = "";
        this.state.suggestions = [];
        this.show(await this.orm.call("vt.dashboard", "trace", [], { lot_id: id }));
    }

    async traceByName() {
        const name = this.state.query.trim();
        if (!name) {
            return;
        }
        this.state.loading = true;
        this.state.error = "";
        this.state.suggestions = [];
        this.show(await this.orm.call("vt.dashboard", "trace", [], { name }));
    }

    show(res) {
        this.state.loading = false;
        if (res.error) {
            this.state.error = res.error;
            this.state.result = null;
            return;
        }
        this.state.result = res;
        this.state.query = res.lot.name;
        this.state.tab = "auto";
    }

    onInput(ev) {
        this.state.query = ev.target.value;
        clearTimeout(this.timer);
        this.timer = setTimeout(async () => {
            this.state.suggestions = this.state.query.length >= 2
                ? await this.orm.call("vt.dashboard", "trace_suggest", [this.state.query])
                : [];
        }, 200);
    }

    onKey(ev) {
        if (ev.key === "Enter") {
            this.traceByName();
        }
    }

    get tab() {
        const r = this.state.result;
        if (!r) {
            return "components";
        }
        if (this.state.tab !== "auto") {
            return this.state.tab;
        }
        return r.components.length || !r.used_in.length ? "components" : "used";
    }

    setTab(t) {
        this.state.tab = t;
    }

    open(act) {
        if (act) {
            this.action.doAction(act);
        }
    }
}

registry.category("actions").add("bess_demo.trace", VtTrace);
