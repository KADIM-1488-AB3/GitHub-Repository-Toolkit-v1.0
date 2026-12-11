# Автор та розробник: KAD1M
"""Перевірка Tkinter та фонової обробки без реального браузера."""
import time
import unittest
from unittest.mock import patch
import github_toolkit as g


class GuiSmoke(unittest.TestCase):
    def test_gui_and_background_result(self):
        app = g.Toolkit()
        try:
            app.update()
            self.assertEqual(len(app.action_buttons), 40)
            app.repo.set('psf/requests')
            with patch.object(g, 'api_result', return_value='Паспорт тестового репозиторію'):
                app.run(('Паспорт', '', 'api', 'info'))
                deadline = time.monotonic() + 10
                while app.busy and time.monotonic() < deadline:
                    app.update()
                    time.sleep(0.02)
                self.assertFalse(app.busy)
                self.assertIn('Паспорт тестового репозиторію', app.output.get('1.0', 'end'))
        finally:
            app.destroy()


if __name__ == '__main__':
    unittest.main()
