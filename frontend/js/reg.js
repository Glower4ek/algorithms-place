import { apiFetch, responseError } from './api.js';

const form = document.querySelector('#reg-form');
const errorMessage = document.querySelector('#error-msg');
const submitButton = form.querySelector('button[type="submit"]');

form.addEventListener('submit', async event => {
    event.preventDefault();
    errorMessage.classList.add('hidden');
    submitButton.disabled = true;

    const fields = new FormData(form);
    const body = {
        email: fields.get('email').trim(),
        first_name: fields.get('first_name').trim(),
        middle_name: fields.get('middle_name').trim() || null,
        last_name: fields.get('last_name').trim(),
        password: fields.get('password'),
        invite_code: fields.get('invite_code').trim(),
    };

    try {
        const response = await apiFetch('/auth/register', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
        });
        if (!response.ok) {
            throw new Error(await responseError(response, 'Не удалось зарегистрироваться.'));
        }

        window.location.replace('/login');
    } catch (error) {
        errorMessage.textContent = error instanceof TypeError ? 'Ошибка соединения с сервером.' : error.message;
        errorMessage.classList.remove('hidden');
    } finally {
        submitButton.disabled = false;
    }
});
