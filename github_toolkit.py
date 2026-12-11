#!/usr/bin/env python3
# Автор та розробник: KAD1M
# Репозиторій: https://github.com/KADIM-1488-AB3/GitHub-Repository-Toolkit-v1.0
"""GitHub Repository Toolkit — український настільний застосунок."""
from __future__ import annotations
import base64
import json
import os
from pathlib import Path
import queue
import re
import shutil
import ssl
import subprocess
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

VERSION = '1.0.1'
BASE = 'https://github.com/'
OWNER = re.compile(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}\Z')
REPO = re.compile(r'[A-Za-z0-9_.-]{1,100}\Z')


def parse_repo(value: str) -> str:
    """Приймає URL, owner/repo та SSH-адреси; повертає owner/repo."""
    value = value.strip()
    if value.startswith('git@github.com:'):
        value = value[len('git@github.com:'):]
    elif value.startswith(('github.com/', 'www.github.com/')):
        value = 'https://' + value
    if '://' in value:
        u = urllib.parse.urlsplit(value)
        if u.scheme not in ('https', 'http', 'ssh') or u.hostname not in ('github.com', 'www.github.com'):
            raise ValueError('Потрібна адреса репозиторію на github.com.')
        if u.password or (u.username and not (u.scheme == 'ssh' and u.username == 'git')) or u.port:
            raise ValueError('Адреса не повинна містити облікові дані або порт.')
        value = u.path
    else:
        value = value.split('?', 1)[0].split('#', 1)[0]
    parts = value.strip('/').split('/')
    if len(parts) < 2:
        raise ValueError('Введіть адресу GitHub або власник/репозиторій.')
    owner, repo = parts[:2]
    if repo.endswith('.git'):
        repo = repo[:-4]
    if not OWNER.fullmatch(owner) or not REPO.fullmatch(repo) or repo in ('.', '..'):
        raise ValueError('Некоректна назва власника або репозиторію.')
    return f'{owner}/{repo}'


# Назва, українське призначення, спосіб запуску, шаблон URL або ідентифікатор.
GROUPS = {
 'Архітектура та ШІ': [
  ('GitDiagram — блок-схема', 'Інтерактивна схема компонентів та їхніх зв’язків.', 'web', 'https://gitdiagram.com/{repo}'),
  ('GitIngest — код і дерево', 'Опис, структура каталогів та текст вихідних файлів.', 'web', 'https://gitingest.com/{repo}'),
  ('DeepWiki — документація', 'Згенерована ШІ документація та запитання щодо коду.', 'web', 'https://deepwiki.com/{repo}'),
  ('GitMCP — доступ для ШІ', 'Формує адресу MCP-сервера і приклад налаштування клієнта.', 'mcp', ''),
  ('GitHub GG — аналіз', 'Огляд та інструменти аналізу репозиторію стороннього сервісу.', 'web', 'https://github.gg/{repo}'),
  ('Repomix — пакування коду', 'Підставляє репозиторій у вебінструмент експорту коду.', 'web', 'https://repomix.com/?repo={encoded}&format=markdown'),
  ('GitPodcast — аудіоогляд', 'Генерація аудіопояснення проєкту на сторонньому сервісі.', 'web', 'https://www.gitpodcast.com/{repo}'),
 ],
 'Редактори та графіки': [
  ('GitHub.dev — редактор', 'Офіційний браузерний редактор GitHub; можливе редагування.', 'web', 'https://github.dev/{repo}'),
  ('GitHub1s — перегляд коду', 'Перегляд файлів у браузерному інтерфейсі, схожому на VS Code.', 'web', 'https://github1s.com/{repo}'),
  ('StackBlitz — вебпроєкт', 'Імпорт сумісних вебпроєктів; може запускати код у браузері.', 'web', 'https://stackblitz.com/github/{repo}'),
  ('Star History — популярність', 'Графік зміни кількості зірок GitHub.', 'web', 'https://www.star-history.com/#{repo}&Date'),
  ('Git History — візуалізація', 'Відкриває сервіс і копіює назву репозиторію для вставлення.', 'history', 'https://git-history.com/'),
  ('Socialify — обкладинка', 'Створення зображення для README або соціальних мереж.', 'web', 'https://socialify.git.ci/{repo}'),
 ],
 'GitHub — статистика': [
  ('Головна сторінка', 'Відкрити оригінальний репозиторій.', 'web', BASE+'{repo}'),
  ('Граф гілок і форків', 'Візуалізація мережі комітів і форків.', 'web', BASE+'{repo}/network'),
  ('Граф залежностей', 'Залежності, доступні через GitHub Insights.', 'web', BASE+'{repo}/network/dependencies'),
  ('Статистика авторів', 'Внесок розробників у репозиторій.', 'web', BASE+'{repo}/graphs/contributors'),
  ('Активність комітів', 'Розподіл комітів за періодами.', 'web', BASE+'{repo}/graphs/commit-activity'),
  ('Частота змін коду', 'Додавання та видалення рядків коду.', 'web', BASE+'{repo}/graphs/code-frequency'),
  ('Зведення активності', 'Огляд активності проєкту (Pulse).', 'web', BASE+'{repo}/pulse'),
  ('Порівняння версій', 'Порівняння гілок, тегів та комітів.', 'web', BASE+'{repo}/compare'),
  ('Гілки', 'Перелік гілок репозиторію.', 'web', BASE+'{repo}/branches'),
  ('Теги', 'Перелік тегів репозиторію.', 'web', BASE+'{repo}/tags'),
  ('Релізи', 'Опубліковані версії та вкладені файли.', 'web', BASE+'{repo}/releases'),
  ('GitHub Actions', 'Автоматизація CI/CD та результати запусків.', 'web', BASE+'{repo}/actions'),
  ('Завантажити ZIP', 'Завантаження архіву основної гілки через GitHub.', 'zip', ''),
 ],
 'Вбудований аналіз': [
  ('Паспорт репозиторію', 'Опис, основна гілка, зірки, форки, ліцензія, дати.', 'api', 'info'),
  ('Дерево каталогів', 'Ієрархія файлів основної гілки через GitHub API.', 'api', 'tree'),
  ('Мови програмування', 'Розподіл обсягу коду за мовами та відсотками.', 'api', 'languages'),
  ('Останні коміти', 'До 30 останніх комітів основної гілки.', 'api', 'commits'),
  ('Учасники', 'До 30 учасників та кількість внесків за даними API.', 'api', 'contributors'),
  ('README', 'Текст основного README; Markdown без виконання коду.', 'api', 'readme'),
  ('Релізи — список', 'До 30 релізів із версіями та датами публікації.', 'api', 'releases'),
  ('Гілки — список', 'До 100 гілок із SHA останнього коміту.', 'api', 'branches'),
 ],
 'Локальні інструменти': [
  ('Git Graph — граф комітів', 'Клонує історію та показує текстовий граф Git у програмі.', 'local', 'graph'),
  ('Tree — локальне дерево', 'Виводить дерево відстежуваних файлів без утиліти tree.', 'local', 'tree'),
  ('Gource — анімація', 'Запускає встановлений Gource для історії змін.', 'local', 'gource'),
  ('Git Truck — аналітика', 'Запускає встановлений Git Truck для локальної копії.', 'local', 'git-truck'),
  ('Repomix — локальний експорт', 'Запускає встановлений Repomix та зберігає Markdown.', 'local', 'repomix'),
 ],
}


def make_url(template: str, repo: str) -> str:
    repo = parse_repo(repo)
    return template.format(repo=repo, encoded=urllib.parse.quote(repo, safe=''))


class GitHubRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urllib.parse.urlsplit(newurl)
        if u.scheme != 'https' or u.hostname != 'api.github.com' or u.port not in (None, 443):
            raise RuntimeError('Заблоковано перенаправлення GitHub API на інший сервер.')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def github_ssl_context() -> ssl.SSLContext:
    """Зберігає системні CA та додає certifi, якщо пакет встановлено."""
    context = ssl.create_default_context()
    try:
        import certifi
    except ImportError:
        return context
    context.load_verify_locations(cafile=certifi.where())
    return context


def github_api(repo: str, suffix: str = ''):
    url = 'https://api.github.com/repos/' + parse_repo(repo) + suffix
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': f'GitHub-Repository-Toolkit/{VERSION}'}
    token = os.environ.get('GITHUB_TOKEN', '').strip()
    if token:
        headers['Authorization'] = 'Bearer ' + token
    try:
        opener = urllib.request.build_opener(
            GitHubRedirect(), urllib.request.HTTPSHandler(context=github_ssl_context())
        )
        with opener.open(urllib.request.Request(url, headers=headers), timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        if e.code in (403, 429) and e.headers.get('X-RateLimit-Remaining') == '0':
            raise RuntimeError('Вичерпано ліміт GitHub API. Зачекайте до його поновлення або задайте GITHUB_TOKEN.') from None
        if e.code == 404:
            raise RuntimeError('Репозиторій або ресурс не знайдено. Перевірте URL та права доступу.') from None
        raise RuntimeError(f'GitHub API повернув помилку HTTP {e.code}.') from None
    except (urllib.error.URLError, ssl.SSLCertVerificationError) as e:
        reason = e.reason if isinstance(e, urllib.error.URLError) else e
        if isinstance(reason, ssl.SSLCertVerificationError):
            raise RuntimeError(
                'Не вдалося перевірити SSL-сертифікат GitHub.\n'
                'Встановіть або оновіть сертифікати в тому самому середовищі Python:\n'
                'python3 -m pip install --upgrade certifi\n'
                'Перезапустіть застосунок. Якщо помилка залишиться, перевірте '
                'довірені CA, системний час та HTTPS-проксі.\n'
                'Перевірка сертифікатів залишається увімкненою.\n'
                f'Технічні подробиці: {reason}'
            ) from None
        raise RuntimeError(f'Помилка мережі: {reason}') from None


def render_tree(paths, max_items=10000):
    root = {}
    for path in sorted(set(paths))[:max_items]:
        node = root
        for part in path.split('/'):
            if part:
                node = node.setdefault(part, {})
    lines = []
    def visit(node, prefix=''):
        entries = sorted(node.items(), key=lambda item: (not bool(item[1]), item[0].casefold()))
        for i, (name, children) in enumerate(entries):
            last = i == len(entries)-1
            lines.append(prefix + ('└── ' if last else '├── ') + name + ('/' if children else ''))
            if children:
                visit(children, prefix + ('    ' if last else '│   '))
    visit(root)
    if len(set(paths)) > max_items:
        lines.append(f'\nПоказано перші {max_items} шляхів.')
    return '\n'.join(lines) or 'Каталог порожній.'


def api_result(repo, kind):
    get = lambda suffix='': github_api(repo, suffix)
    if kind == 'info':
        d = get()
        labels = [('Повна назва', d.get('full_name')), ('Опис', d.get('description')), ('Доступ', 'приватний' if d.get('private') else 'публічний'), ('Основна гілка', d.get('default_branch')), ('Основна мова', d.get('language')), ('Зірки', d.get('stargazers_count')), ('Форки', d.get('forks_count')), ('Відкриті issues та PR', d.get('open_issues_count')), ('Ліцензія', (d.get('license') or {}).get('spdx_id')), ('Створено', d.get('created_at')), ('Останній push', d.get('pushed_at')), ('Розмір, КБ', d.get('size')), ('Адреса', d.get('html_url'))]
        return '\n'.join(f'{key}: {value if value is not None else "—"}' for key,value in labels)
    if kind == 'tree':
        branch = get()['default_branch']
        d = get('/git/trees/' + urllib.parse.quote(branch, safe='') + '?recursive=1')
        result = f'Основна гілка: {branch}\n\n' + render_tree([i['path'] for i in d.get('tree', []) if i.get('type') != 'tree'])
        return result + ('\n\nУвага: GitHub повернув неповне дерево.' if d.get('truncated') else '')
    if kind == 'languages':
        d = get('/languages'); total = sum(d.values())
        return '\n'.join(f'{k:20} {v/total:7.1%}  {"█"*round(35*v/total)}  {v:,} Б' for k,v in sorted(d.items(), key=lambda x:-x[1])) if total else 'Дані про мови відсутні.'
    if kind == 'commits':
        d = get('/commits?per_page=30')
        return '\n\n'.join(f"{x['sha'][:9]}  {x['commit']['author']['date']}  {x['commit']['author']['name']}\n{x['commit']['message']}" for x in d) or 'Комітів немає.'
    if kind == 'contributors':
        return '\n'.join(f"{x['login']}: {x['contributions']} внесків" for x in get('/contributors?per_page=30')) or 'Даних немає.'
    if kind == 'readme':
        d = get('/readme')
        if d.get('encoding') != 'base64':
            raise RuntimeError('GitHub не повернув README у підтримуваному форматі.')
        return base64.b64decode(d['content']).decode('utf-8', errors='replace')
    if kind == 'releases':
        return '\n\n'.join(f"{x['tag_name']} — {x.get('name') or 'Без назви'}\nОпубліковано: {x.get('published_at') or '—'}\n{x['html_url']}" for x in get('/releases?per_page=30')) or 'Релізів немає.'
    if kind == 'branches':
        return '\n'.join(f"{x['name']}  {x['commit']['sha'][:12]}" for x in get('/branches?per_page=100')) or 'Гілок немає.'
    raise ValueError('Невідомий модуль аналізу.')


def run_command(args, cwd=None):
    env = os.environ.copy(); env['GIT_TERMINAL_PROMPT'] = '0'
    # Не передаємо API-токен стороннім процесам.
    env.pop('GITHUB_TOKEN', None)
    p = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, errors='replace', timeout=300, check=False)
    if p.returncode:
        raise RuntimeError(f'Команда завершилася з кодом {p.returncode}.\n{p.stderr[-4000:]}')
    return p.stdout


def local_result(repo, kind, destination=None):
    installs = {'gource': 'brew install gource', 'git-truck': 'npm install -g git-truck@latest', 'repomix': 'npm install -g repomix'}
    if kind in installs and not shutil.which(kind):
        raise RuntimeError(f'Інструмент {kind} не встановлено або відсутній у PATH.\nКоманда встановлення: {installs[kind]}')
    if not shutil.which('git'):
        raise RuntimeError('Git не встановлено або відсутній у PATH.')
    if kind == 'repomix':
        output = run_command(['repomix', '--remote', BASE+repo, '--style', 'markdown', '--output', str(destination)])
        if not Path(destination).is_file():
            raise RuntimeError('Repomix не створив очікуваний файл.\n'+output[-3000:])
        return f'Експорт збережено: {destination}\n\n'+output[-4000:]
    # Окремий тимчасовий каталог, без запуску коду або підмодулів репозиторію.
    folder = Path(tempfile.mkdtemp(prefix='github-toolkit-'))
    path = folder / 'repo'
    try:
        run_command(['git', '-c', 'core.hooksPath='+os.devnull, 'clone', '--no-recurse-submodules', '--no-checkout', BASE+repo+'.git', str(path)])
        if kind == 'graph':
            return run_command(['git', 'log', '--graph', '--oneline', '--all', '--decorate', '-n', '300'], cwd=path)
        if kind == 'tree':
            files = run_command(['git', 'ls-tree', '-r', '--name-only', '-z', 'HEAD'], cwd=path).split('\0')
            return render_tree([p for p in files if p])
        if kind in ('gource', 'git-truck'):
            env = os.environ.copy(); env.pop('GITHUB_TOKEN', None)
            # Зберігаємо копію до завершення графічного процесу.
            p = subprocess.Popen([kind, str(path)], cwd=folder, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            def cleanup(process=p, directory=folder):
                process.wait(); shutil.rmtree(directory, ignore_errors=True)
            threading.Thread(target=cleanup, daemon=True).start()
            folder = None
            return f'Запущено {kind}. PID: {p.pid}.\nРезультат відкриється у вікні інструменту або браузері.\nЯкщо вікно не з’явилось, перевірте встановлення та запустіть інструмент у терміналі.'
        raise ValueError('Невідомий локальний інструмент.')
    finally:
        if folder is not None:
            shutil.rmtree(folder, ignore_errors=True)


class Toolkit(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f'GitHub Repository Toolkit · {VERSION} · Українська')
        self.geometry('1140x780'); self.minsize(760, 580)
        self.configure(bg='#17212e')
        self.jobs = queue.Queue(); self.busy = False
        self.repo = tk.StringVar(); self.status = tk.StringVar(value='Готово до роботи. Вставте адресу репозиторію.')
        self.action_buttons = []
        self.build(); self.after(100, self.poll)

    def build(self):
        style = ttk.Style(self); style.theme_use('clam')
        style.configure('.', font=('Arial', 11), background='#17212e', foreground='#e5edf5')
        style.configure('TFrame', background='#17212e')
        style.configure('TLabel', background='#17212e', foreground='#e5edf5')
        style.configure('Muted.TLabel', foreground='#a9b9ca')
        style.configure('TButton', padding=(10, 7), background='#27384b', foreground='#eef5ff', borderwidth=0)
        style.map('TButton', background=[('active','#36536c'),('disabled','#202b38')], foreground=[('disabled','#77899b')])
        style.configure('Accent.TButton', background='#176bb0', foreground='white')
        style.configure('TEntry', fieldbackground='#253448', foreground='white', insertcolor='white', padding=8)
        style.configure('TNotebook', background='#17212e', borderwidth=0)
        style.configure('TNotebook.Tab', padding=(10,9), background='#27384b', foreground='#b8c8d9')
        style.map('TNotebook.Tab', background=[('selected','#176bb0')], foreground=[('selected','white')])
        root = ttk.Frame(self, padding=16); root.pack(fill='both', expand=True)
        ttk.Label(root, text='GitHub Repository Toolkit', font=('Arial', 24, 'bold')).pack(anchor='w')
        ttk.Label(root, text='Єдиний центр аналізу, візуалізації та експорту GitHub-репозиторіїв', style='Muted.TLabel').pack(anchor='w', pady=(2,14))
        ttk.Label(root, text='Адреса репозиторію (URL або власник/репозиторій)').pack(anchor='w')
        line = ttk.Frame(root); line.pack(fill='x', pady=(5,12))
        self.entry = ttk.Entry(line, textvariable=self.repo); self.entry.pack(side='left', fill='x', expand=True)
        self.entry.bind('<Return>', lambda _: self.run(('Паспорт репозиторію','','api','info')))
        ttk.Button(line,text='Вставити',command=self.paste).pack(side='left', padx=(7,0))
        ttk.Button(line,text='Очистити',command=lambda:self.repo.set('')).pack(side='left', padx=(7,0))
        b=ttk.Button(line,text='Перевірити',style='Accent.TButton',command=lambda:self.run(('Паспорт репозиторію','','api','info'))); b.pack(side='left', padx=(7,0)); self.action_buttons.append(b)
        tabs=ttk.Notebook(root); tabs.pack(fill='x', pady=(0,12))
        for group, actions in GROUPS.items():
            pane=ttk.Frame(tabs,padding=8); tabs.add(pane,text=group)
            for c in (0,1): pane.columnconfigure(c,weight=1,uniform='tools')
            for i, action in enumerate(actions):
                name, desc, mode, target=action
                cell=ttk.Frame(pane,padding=(4,3)); cell.grid(row=i//2,column=i%2,sticky='nsew')
                btn=ttk.Button(cell,text=name,command=lambda a=action:self.run(a)); btn.pack(fill='x'); self.action_buttons.append(btn)
                # Коротка підказка під кожною кнопкою.
                ttk.Label(cell,text=desc,style='Muted.TLabel',font=('Arial',9),wraplength=340).pack(anchor='w',pady=(2,0))
        bar=ttk.Frame(root); bar.pack(fill='x')
        ttk.Label(bar,text='Результат / журнал дій',font=('Arial',13,'bold')).pack(side='left')
        for label, cmd in [('Очистити журнал',self.clear),('Зберегти TXT',self.save),('Копіювати',self.copy_output)]:
            ttk.Button(bar,text=label,command=cmd).pack(side='right',padx=(5,0))
        out=ttk.Frame(root); out.pack(fill='both',expand=True,pady=(7,8))
        self.output=tk.Text(out,wrap='none',bg='#101822',fg='#e2e8f0',insertbackground='white',font=('Menlo' if os.sys.platform=='darwin' else 'TkFixedFont',10),relief='flat',padx=10,pady=10)
        sy=ttk.Scrollbar(out,orient='vertical',command=self.output.yview); sx=ttk.Scrollbar(out,orient='horizontal',command=self.output.xview)
        self.output.configure(yscrollcommand=sy.set,xscrollcommand=sx.set,state='disabled')
        out.columnconfigure(0,weight=1); out.rowconfigure(0,weight=1)
        self.output.grid(row=0,column=0,sticky='nsew'); sy.grid(row=0,column=1,sticky='ns'); sx.grid(row=1,column=0,sticky='ew')
        ttk.Label(root,textvariable=self.status,style='Muted.TLabel',wraplength=950).pack(anchor='w')
        self.write('Вітаємо! Вставте URL GitHub, оберіть вкладку та потрібний інструмент.\nЗовнішні сервіси відкриваються в браузері; локальні результати — тут.\nНе передавайте приватні репозиторії стороннім сервісам без дозволу.')
        self.entry.focus_set()

    def write(self,text):
        self.output.configure(state='normal'); self.output.delete('1.0','end'); self.output.insert('1.0',text); self.output.configure(state='disabled')
    def clear(self): self.write(''); self.status.set('Журнал очищено.')
    def paste(self):
        try: self.repo.set(self.clipboard_get().strip())
        except tk.TclError: self.status.set('Буфер обміну порожній або не містить тексту.')
    def copy(self,text): self.clipboard_clear(); self.clipboard_append(text); self.update_idletasks()
    def copy_output(self): self.copy(self.output.get('1.0','end-1c')); self.status.set('Результат скопійовано.')
    def save(self):
        path=filedialog.asksaveasfilename(defaultextension='.txt',filetypes=[('Текст UTF-8','*.txt'),('Усі файли','*')],initialfile='github-result.txt')
        if path:
            try: Path(path).write_text(self.output.get('1.0','end-1c'),encoding='utf-8'); self.status.set(f'Збережено: {path}')
            except OSError as e: messagebox.showerror('Помилка збереження',str(e))
    def open_url(self,url):
        if not webbrowser.open(url,new=2): raise RuntimeError('Не вдалося запустити браузер. Скопіюйте адресу з журналу.')
    def run(self,action):
        if self.busy: return
        name, desc, mode, target=action
        try: repo=parse_repo(self.repo.get())
        except ValueError as e: messagebox.showwarning('Некоректна адреса',str(e)); return
        header=f'{name}\nРепозиторій: {repo}\n{desc}\n\n'
        self.write(header); self.status.set(name)
        try:
            if mode in ('web','history'):
                url=make_url(target,repo)
                if mode=='history': self.copy(repo)
                if not url.startswith(BASE) and not url.startswith('https://github.dev/'):
                    warning = 'Адреса репозиторію буде передана сторонньому сервісу. Не передавайте конфіденційні дані.'
                    if 'stackblitz.com' in url: warning += '\nStackBlitz може встановлювати залежності та запускати код. Відкривайте лише довірені проєкти.'
                    if not messagebox.askokcancel('Зовнішній сервіс',warning+'\nПродовжити?'):
                        self.status.set('Дію скасовано.'); return
                self.write(header+url+ ('\n\nНазву скопійовано. Вставте її в поле сервісу.' if mode=='history' else ''))
                self.open_url(url); self.status.set('Запит передано браузеру. Результат формує зовнішній сервіс.'); return
            if mode=='mcp':
                url='https://gitmcp.io/'+repo
                config=json.dumps({'mcpServers':{'github-repo':{'url':url}}},indent=2,ensure_ascii=False)
                self.write(header+url+'\n\nПриклад конфігурації клієнта з підтримкою віддаленого MCP:\n'+config+'\n\nФормат залежить від клієнта. Адресу endpoint скопійовано.'); self.copy(url); self.status.set('Адресу MCP скопійовано. З’єднання не встановлювалося.'); return
            dest=None
            if mode=='local':
                if not messagebox.askokcancel('Локальний інструмент','Буде завантажено копію репозиторію або запущено встановлену утиліту.\nПродовжити?'): self.status.set('Дію скасовано.'); return
                if target=='repomix':
                    dest=filedialog.asksaveasfilename(defaultextension='.md',initialfile=repo.replace('/','-')+'.md',filetypes=[('Markdown','*.md')]);
                    if not dest: self.status.set('Дію скасовано.'); return
            self.busy=True
            for b in self.action_buttons: b.state(['disabled'])
            self.status.set('Виконується запит…')
            def worker():
                try:
                    if mode=='api': result=api_result(repo,target)
                    elif mode=='zip': result=BASE+repo+'/archive/refs/heads/'+urllib.parse.quote(github_api(repo)['default_branch'],safe='')+'.zip'
                    else: result=local_result(repo,target,dest)
                    self.jobs.put((header,result,mode=='zip',None))
                except Exception as e: self.jobs.put((header,'',False,str(e)))
            threading.Thread(target=worker,daemon=True).start()
        except Exception as e: self.write(header+str(e)); self.status.set('Помилка виконання.')
    def poll(self):
        try:
            header,result,open_result,error=self.jobs.get_nowait()
            self.busy=False
            for b in self.action_buttons: b.state(['!disabled'])
            self.write(header+('Помилка: '+error if error else result))
            self.status.set('Помилка виконання.' if error else 'Готово.')
            if open_result:
                try: self.open_url(result)
                except RuntimeError as e: self.status.set(str(e))
        except queue.Empty: pass
        self.after(100,self.poll)


if __name__=='__main__':
    Toolkit().mainloop()
