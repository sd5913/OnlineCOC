const byId = id => document.getElementById(id);
const status = byId('status');
let csrf, ready = false;

async function request(path, body) {
    const response = await fetch('/manager/api/' + path, body === undefined ? {} : {
        method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf},
        body: JSON.stringify(body)
    });
    const result = await response.json();
    if (!response.ok) throw Error(result.code || 'REQUEST_FAILED');
    return result;
}

async function run(action) {
    const buttons = [...document.querySelectorAll('button')];
    buttons.forEach(b => b.disabled = true);
    try { await action(); }
    catch (e) { status.textContent = '操作失败 / Failed · ' + e.message; }
    finally { buttons.forEach(b => b.disabled = !ready); }
}

function flags(value) {
    const label = ok => ok ? '可用 / Available' : '不可用 / Unavailable';
    byId('flags').textContent = '服务器 / Server · ' + label(value.serverAvailable)
        + '　额度 / Quota · ' + label(value.quotaAvailable);
}

byId('trial').onsubmit = e => {
    e.preventDefault();
    run(async () => {
        const code = byId('code').value.trim();
        byId('code').value = '';
        flags(await request('trial/setup', {code}));
        status.textContent = '试用码已保存 / Trial code saved';
    });
};
byId('check').onclick = () => run(async () => { flags(await request('trial/status')); status.textContent = ''; });
byId('owner').onsubmit = e => {
    e.preventDefault();
    run(async () => {
        const secret = byId('key').value.trim();
        byId('key').value = '';
        await request('providers/deepseek-main/credential', {secret});
        status.textContent = '个人密钥已保存 / Personal key saved';
    });
};
byId('probe').onclick = () => run(async () => {
    status.textContent = '测试中 / Testing…';
    await request('providers/deepseek-main/probe', {});
    status.textContent = '连接成功 / Connected';
});
await run(async () => {
    const token = new URLSearchParams(location.hash.slice(1)).get('unlock');
    history.replaceState(null, '', location.pathname);
    if (token) await request('unlock', {key: token});
    csrf = (await request('session')).csrf;
    ready = true;
});
