import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

export default class MintUIEasyEntry extends Extension {
    enable() {
        this._a = setTimeout(() => {
            try { if (Main.overview.visible) Main.overview.hide(); } catch (e) {}
        }, 800);
        this._b = setTimeout(() => {
            try { if (Main.overview.visible) Main.overview.hide(); } catch (e) {}
        }, 3200);
    }
    disable() {
        if (this._a) { clearTimeout(this._a); this._a = 0; }
        if (this._b) { clearTimeout(this._b); this._b = 0; }
    }
}
