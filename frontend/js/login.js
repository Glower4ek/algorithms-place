document.addEventListener('DOMContentLoaded', () => {
    const loginForm = document.getElementById('login-form');
    
    if (loginForm) {
        loginForm.addEventListener('submit', async function(event) {
            event.preventDefault();
            
            const email = document.getElementById('email').value.trim();
            const password = document.getElementById('password').value;
            const errorMsg = document.getElementById('error-msg');

            if (errorMsg) {
                errorMsg.classList.add('hidden');
            }
            // OAuth2PasswordRequestForm на бэкенде ждёт поля username и password
            const formData = new URLSearchParams();
            formData.append('username', email);
            formData.append('password', password);

            try {
                const response = await fetch('http://127.0.0.1:8000/auth/login', {
                    method: 'POST',
                    body: formData
                });

                const data = await response.json();

                if (!response.ok) {
                    if (errorMsg) {
                        errorMsg.innerText = data.detail || 'Неверный логин или пароль';
                        errorMsg.classList.remove('hidden');
                    }
                    return;
                }
                // 1. Сохраняем JWT-токен в память браузера
                localStorage.setItem('token', data.access_token);

                // 2. Расшифровываем полезную нагрузку (payload) токена
                const payloadBase64 = data.access_token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
                const payload = JSON.parse(atob(payloadBase64));

                // 3. Система сама определяет, куда направить пользователя
                if (payload.role === 'TEACHER') {
                    window.location.href = 'teacher.html';
                } else {
                    window.location.href = 'index.html';
                }
            } catch (err) {
                if (errorMsg) {
                    errorMsg.innerText = 'Ошибка соединения с сервером';
                    errorMsg.classList.remove('hidden');
                }
            }
        });
    }
});

