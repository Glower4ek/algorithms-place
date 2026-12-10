const tokenKey = 'access_token';
const legacyTokenKey = 'token';
const rolePages = { STUDENT: '/index', TEACHER: '/teacher' };

function accessToken() {
    return localStorage.getItem(tokenKey) || localStorage.getItem(legacyTokenKey);
}

function clearToken() {
    localStorage.removeItem(tokenKey);
    localStorage.removeItem(legacyTokenKey);
}

function readSession(token) {
    try {
        const encoded = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
        const padded = encoded.padEnd(Math.ceil(encoded.length / 4) * 4, '=');
        const bytes = Uint8Array.from(atob(padded), char => char.charCodeAt(0));
        const session = JSON.parse(new TextDecoder().decode(bytes));
        if (Object.hasOwn(rolePages, session.role) && session.exp > Date.now() / 1000) {
            return session;
        }
    } catch {
        // An unreadable token is treated as a missing session.
    }
    return null;
}

export function openSession(token) {
    const session = readSession(token);
    if (!session) return false;

    clearToken();
    localStorage.setItem(tokenKey, token);
    window.location.replace(rolePages[session.role]);
    return true;
}

export function requireRole(role) {
    const session = readSession(accessToken());
    if (!session) {
        logout();
        return null;
    }
    if (session.role !== role) {
        window.location.replace(rolePages[session.role]);
        return null;
    }
    return session;
}

export function logout() {
    clearToken();
    if (window.location.pathname !== '/login') window.location.replace('/login');
}

export async function apiFetch(path, options = {}) {
    const url = new URL(path, window.location.origin);
    if (url.origin !== window.location.origin) throw new TypeError('API URL must be same-origin');

    const sentToken = accessToken();
    const headers = new Headers(options.headers);
    if (sentToken) headers.set('Authorization', `Bearer ${sentToken}`);

    const response = await fetch(url, { ...options, headers });
    if (response.status === 401 && sentToken === accessToken()) logout();
    return response;
}

export async function responseError(response, fallback) {
    try {
        const { detail } = await response.json();
        if (typeof detail === 'string') return detail;
        if (Array.isArray(detail)) {
            return detail.map(issue => issue.msg).filter(Boolean).join('. ') || fallback;
        }
    } catch {
        // The API may return a non-JSON error page.
    }
    return fallback;
}
