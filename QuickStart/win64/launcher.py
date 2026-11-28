"""Launch a bundled host or open the optional tools menu."""
import argparse, os, subprocess, sys, tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox

ROOT=Path(__file__).resolve().parents[1]
PYTHON=ROOT/'engineering/.venv/Scripts/python.exe'
def command(action):
    if action=='Local':return [str(PYTHON),'-B',str(ROOT/'package/game_panel.py'),'--mode','local','--no-ai','--data-dir',str(ROOT/'userdata/rooms')]
    if action=='AI':return [str(PYTHON),'-B',str(ROOT/'integrations/ai/course_ai_panel.py'),'--project-root',str(ROOT),'--data-dir',str(ROOT/'userdata/ai'),'--port','8776','--room-url','http://127.0.0.1:8899']
    if action=='Network':return [str(PYTHON),'-B',str(ROOT/'package/network_panel.py')]
    if action=='Basic':return [str(ROOT/'QuickStart/启动OnlineCOC.exe')]
    raise ValueError(action)
def launch(action):
    args=command(action)
    if action=='AI' and not (ROOT/'integrations/ai/course_ai_panel.py').exists():raise RuntimeError('AI component is not included in this build.')
    if action=='Network' and not (ROOT/'network/setup-network.ps1').exists():raise RuntimeError('Network component is not included in this build.')
    env=os.environ.copy()
    for key in ('ONLINECOC_BOOTSTRAP_PASSWORD','ONLINECOC_DEEPSEEK_API_KEY','OPENAI_API_KEY','PYTHONHOME','PYTHONPATH'):env.pop(key,None)
    env['PYTHONDONTWRITEBYTECODE']='1';env['PYTHONUTF8']='1'
    subprocess.Popen(args,cwd=ROOT,env=env,creationflags=subprocess.CREATE_NO_WINDOW)
def menu(smoke=False):
    root = tk.Tk()
    root.title('OnlineCOC · 工具 / Tools')
    frame = ttk.Frame(root, padding=16)
    frame.pack(fill='both', expand=True)

    def open_tool(action):
        try:
            launch(action)
        except (OSError, RuntimeError) as error:
            messagebox.showerror('启动失败 / Launch failed', str(error), parent=root)

    tools = [('Network', '联机 / Multiplayer'), ('AI', 'AI 设置 / AI settings'),
             ('Basic', '引擎测试台 / Engine console')]
    for action, label in tools:
        ttk.Button(frame, text=label, command=lambda a=action: open_tool(a)).pack(fill='x', pady=4)
    if smoke:
        root.withdraw()
        root.update()
        print('PREVIEW_MENU_TK_OK', root.tk.call('info', 'patchlevel'))
        root.destroy()
        return
    root.mainloop()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--action',default='Menu');args=p.parse_args()
    menu(args.action=='Smoke') if args.action in ('Menu','Smoke') else launch(args.action)
