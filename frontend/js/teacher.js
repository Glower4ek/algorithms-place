// 1. Кнопка выхода
    const logoutBtn = document.getElementById('logout-btn');
    if (logoutBtn) {
        logoutBtn.addEventListener('click', () => {
            localStorage.removeItem('token');
            window.location.href = 'login.html';
        });
    }

async function loadSubmissions() {
    const listEl = document.getElementById('submissions-list');
    const token = localStorage.getItem('token');

    const response = await fetch('http://127.0.0.1:8000/submissions', {
        headers: { 'Authorization': `Bearer ${token}` }
    });

    if (!response.ok) {
        listEl.innerHTML = '<div class="empty-state">Не удалось загрузить решения</div>';
        return;
    }

    const submissions = await response.json();
    if (submissions.length === 0) {
        listEl.innerHTML = '<div class="empty-state">Отправленных решений пока нет</div>';
        return;
    }

    listEl.innerHTML = '';
    submissions.forEach(sub => {
        const row = document.createElement('div');
        row.className = 'task-row';
        row.style.cursor = 'pointer';
        row.innerHTML = `
            <div>
                <strong>Посылка #${sub.id}</strong> (Задача #${sub.problem_id})
                <div style="font-size: 12px; color: #64748B;">Студент ID: ${sub.user_id}</div>
            </div>
            <span class="badge">${sub.status || 'На проверке'}</span>
        `;
        row.addEventListener('click', () => {
            document.getElementById('review-sub-title').innerText = `Посылка #${sub.id}`;
            document.getElementById('review-sub-meta').innerText = `Задача #${sub.problem_id} • Студент ID: ${sub.user_id}`;
            document.getElementById('review-code-view').innerText = sub.input_code;
            document.getElementById('review-comment').value = sub.notes || '';
        });
        listEl.appendChild(row);
    });
}