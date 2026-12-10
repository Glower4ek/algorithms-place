import { apiFetch, logout, requireRole, responseError } from './api.js';
import { initials, renderProfile, taskStatuses, taskUrl } from './student.js';

const element = (id) => document.getElementById(id);

function renderTask(problem) {
    const row = element('task-template').content.cloneNode(true);
    const status = taskStatuses[problem.status] || taskStatuses.NOT_STARTED;
    const badge = row.querySelector('.status-badge');
    badge.classList.add(status.style);
    badge.textContent = status.label;
    if (status.detail) badge.title = status.detail;

    row.querySelector('.task-row-title').textContent = problem.title;
    row.querySelector('.task-difficulty').textContent = problem.difficulty;
    const link = row.querySelector('a');
    link.href = taskUrl(problem.id);
    link.textContent = status.action;
    link.setAttribute('aria-label', `${status.action} · ${problem.title}`);
    return row;
}

function renderTopics(topics) {
    const sections = topics.map((topic, index) => {
        const section = element('topic-template').content.cloneNode(true);
        section.querySelector('details').open = index === 0;
        section.querySelector('.accordion-title').textContent = topic.name;
        section.querySelector('.accordion-content').append(...topic.problem.map(renderTask));
        return section;
    });
    element('topics').replaceChildren(...sections);
    element('dashboard-message').textContent = topics.length ? '' : 'В вашей группе пока нет задач.';

    const problems = topics.flatMap((topic) => topic.problem);
    const nextProblem = problems.find((problem) => problem.status === 'REJECTED')
        || problems.find((problem) => problem.status === 'NOT_STARTED');
    if (nextProblem) {
        const link = element('continue-task');
        link.href = taskUrl(nextProblem.id);
        link.hidden = false;
    }
}

function renderProgress(progress) {
    const percentage = progress.total ? Math.round(100 * progress.accepted / progress.total) : 0;
    element('progress-count').textContent = progress.accepted;
    element('progress-total').textContent = `/ ${progress.total}`;
    element('accepted-count').textContent = progress.accepted;
    element('review-count').textContent = progress.on_review;
    element('remaining-count').textContent = progress.remaining;
    element('progress-fill').style.width = `${percentage}%`;
    element('progress-bar').setAttribute('aria-valuenow', percentage);
}

function renderReplies(replies) {
    const container = element('teacher-replies');
    if (!replies.length) {
        container.textContent = 'Комментариев пока нет.';
        return;
    }

    container.replaceChildren(...replies.map((reply) => {
        const card = element('reply-template').content.cloneNode(true);
        card.querySelector('.teacher-avatar').textContent = initials(reply.teacher_name || 'Преподаватель');
        card.querySelector('.teacher-meta').textContent = reply.teacher_name || 'Преподаватель';
        card.querySelector('.feedback-task').textContent = reply.problem_title;
        card.querySelector('.feedback-text').textContent = reply.comment;
        const link = card.querySelector('a');
        link.href = taskUrl(reply.problem_id, reply.submission_id);
        link.textContent = reply.status === 'INCORRECT' ? 'Перейти к замечаниям' : 'Открыть решение';
        return card;
    }));
}

async function loadDashboard() {
    try {
        const response = await apiFetch('/dashboard');
        if (!response.ok) throw new Error(await responseError(response, 'Не удалось загрузить дашборд.'));

        const data = await response.json();
        renderTopics(data.topics);
        renderProgress(data.progress);
        renderReplies(data.teacher_replies);
    } catch (error) {
        element('dashboard-message').textContent = error.message;
        element('teacher-replies').textContent = 'Не удалось загрузить ответы.';
    }
}

if (requireRole('STUDENT')) {
    element('logout-btn').addEventListener('click', logout);
    renderProfile(element('profile'), element('profile-avatar'), element('profile-name'));
    loadDashboard();
}
