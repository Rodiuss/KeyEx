"""ListView, который сам управляет стрелками у пунктов меню."""

from textual.widgets import ListView

from widgets.menu_item import MenuItem


class CustomListView(ListView):
    def on_mount(self) -> None:
        if self.index is None and self.children:
            self.index = 0
        self._update_arrows()

    def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        event.stop()
        self._update_arrows()

    def _update_arrows(self) -> None:
        current = None
        if self.index is not None and 0 <= self.index < len(self.children):
            current = self.children[self.index]
        for item in self.query(MenuItem):
            item.set_selected(item is current)
