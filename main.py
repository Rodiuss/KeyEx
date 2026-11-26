from textual.app import App, ComposeResult
from textual.containers import Center, Middle, Vertical
from textual.widgets import Label, ListItem, ListView
from textual.binding import Binding

class MenuItem(ListItem):
    '''Кастомный элемент списка'''
    def __init__(self, label: str, action_key: str):
        super().__init__()
        self.action_key = action_key
        self._label_text = label
        self._label = Label(label)

    def compose(self) -> ComposeResult:
        yield self._label

    def set_selected(self, selected: bool) -> None:
        '''Меняет текст с курсором или без.'''
        if selected:
            self._label.update(f'▶ {self._label_text}')
        else:
            self._label.update(f'  {self._label_text}')

class TkeybrApp(App):
    CSS = ''' 
        Screen {
        background: #333333;
        color: #d3d3d3;
    }
    /* Главный контейнер: центрирует всё содержимое по вертикали и горизонтали */
    #main-container {
        width: 100%;
        height: 100%;
        align: center middle;
    }
    /* Блок с заголовками и меню */
    #content-wrapper {
        width: auto;
        height: auto;
        align: center middle;
    }
    .title {
        text-style: bold;
        color: #ffffff;
        padding-bottom: 1;
        text-align: center;
        width: 100%;
    }
    .subtitle {
        color: #a0a0a0;
        padding-bottom: 2;
        text-align: center;
        width: 100%;
    }
    /* Список меню: центрируем его содержимое */
    ListView {
        width: 40;           /* Ширина списка */
        height: auto;
        background: transparent;
        border: none;
        align: center middle; /* Центрирование элементов внутри списка */
    }
    ListItem {
        padding: 0 1;
        text-align: center;   /* Центрирование текста в пункте */
    }
    Footer {
        background: #2d2d2d;
        color: #808080;
    }
    '''

    BINDINGS = [
        Binding('up', 'cursor_up', 'Navigate', show=False),
        Binding('down', 'cursor_down', 'Navigate', show=False),
        Binding('enter', 'select', 'Select', show=True),
        Binding('q', 'quit', 'Quit', show=True),
    ]

    def compose(self) -> ComposeResult:
        # Главный контейнер, который центрирует всё по вертикали и горизонтали
        with Center(id='main-container'):
            with Middle():
                with Vertical(id='content-wrapper'):
                    yield Label('Welcome to tkeybr!', classes='title')
                    yield Label('Master your keyboard with adaptive practice', classes='subtitle')
                    
                    # Меню
                    with Center():
                        with ListView():
                            yield MenuItem('Start Practice', 'start')
                            yield MenuItem('View Statistics', 'stats')
                            yield MenuItem('Help', 'help')
                            yield MenuItem('Settings', 'settings')
                            yield MenuItem('Quit', 'quit')

    def on_mount(self) -> None:
        '''Устанавливаем курсор на первый элемент при запуске.'''
        list_view = self.query_one(ListView)
        list_view.focus()
        first_item = list_view.children[0]
        first_item.set_selected(True)

    def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        for item in self.query(MenuItem):
            item.set_selected(False)
            item.styles.background = "#333333"
            item.query_one(Label).styles.background = "#333333"
        if event.item:
            event.item.set_selected(True)
            event.item.styles.background = "#3a4250"
            event.item.query_one(Label).styles.background = "#3a4250"

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        '''Обработка выбора пункта меню'''

        item = event.item

        assert isinstance(item, MenuItem)

        if item.action_key == 'quit':
            self.exit()
        elif item.action_key == 'start':
            self.notify('Starting practice')
        else:
            self.notify(f'Selected: {item.action_key}')


if __name__ == '__main__':
    app = TkeybrApp()
    app.run()




