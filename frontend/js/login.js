import { apiFetch, openSession, responseError } from './api.js';

const form = document.querySelector('#login-form');
const errorMessage = document.querySelector('#error-msg');
const submitButton = form.querySelector('button[type="submit"]');

form.addEventListener('submit', async event => {
    event.preventDefault();
    errorMessage.classList.add('hidden');
    submitButton.disabled = true;

    const fields = new FormData(form);
    const body = new URLSearchParams({
        username: fields.get('email').trim(),
        password: fields.get('password'),
    });

    try {
        const response = await apiFetch('/auth/login', { method: 'POST', body });
        if (!response.ok) {
            throw new Error(await responseError(response, 'Не удалось войти.'));
        }
        const { access_token: token } = await response.json();
        if (!openSession(token)) {
            throw new Error('Сервер вернул недействительный токен.');
        }
    } catch (error) {
        errorMessage.textContent = error instanceof TypeError ? 'Ошибка соединения с сервером.' : error.message;
        errorMessage.classList.remove('hidden');
    } finally {
        submitButton.disabled = false;
    }
});

