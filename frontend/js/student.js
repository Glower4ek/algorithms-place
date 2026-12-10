import { apiFetch } from './api.js';

export const taskStatuses = {
    NOT_STARTED: { label: 'Не начато', style: 'status-default', action: 'Решить →' },
    TESTING: { label: 'Проверка', style: 'status-pending', action: 'Посмотреть', detail: 'Автоматические тесты' },
    ON_REVIEW: { label: 'Проверка', style: 'status-pending', action: 'Посмотреть', detail: 'У преподавателя' },
    REJECTED: { label: 'Замечания', style: 'status-rejected', action: 'Открыть' },
    ACCEPTED: { label: 'Зачтено', style: 'status-accepted', action: 'Смотреть решение' },
};

export function taskUrl(problemId, submissionId) {
    const query = new URLSearchParams({ id: problemId });
    if (submissionId != null) query.set('submission', submissionId);
    return `/task?${query}`;
}

export function initials(name) {
    return name.trim().split(/\s+/).slice(0, 2).map((word) => word[0] || '').join('').toUpperCase();
}

export async function renderProfile(container, avatar, nameLabel) {
    try {
        const response = await apiFetch('/me');
        if (!response.ok) return;

        const user = await response.json();
        const name = [user.first_name, user.last_name].filter(Boolean).join(' ');
        if (!name) return;

        avatar.textContent = initials(name);
        container.title = name;
        if (nameLabel) nameLabel.textContent = name;
        container.hidden = false;
    } catch {
        // Загрузка профиля не мешает работе с задачами.
    }
}
