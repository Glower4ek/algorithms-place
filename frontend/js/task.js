import { apiFetch, requireRole, responseError } from './api.js';
import { renderProfile, taskStatuses, taskUrl } from './student.js';

const element = (id) => document.getElementById(id);
const query = new URLSearchParams(window.location.search);
const dateFormat = new Intl.DateTimeFormat('ru-RU', { dateStyle: 'short', timeStyle: 'short' });
const numberFormat = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 3 });
const verdictLabels = {
    PENDING: 'Проверяются тесты',
    ACCEPTED: 'Тесты пройдены',
    'Wrong Answer': 'Неверный ответ',
    'Runtime Error': 'Ошибка выполнения',
    'Time Limit Exception': 'Превышено время выполнения',
    ERROR: 'Ошибка проверки',
};

let problemId = readId('id');
let attemptToReveal = readId('submission');
let problemReady = false;
let attemptsReady = false;
let starterCode = '';
let latestAttemptCode = null;
let draftKey = null;
let editorEdited = false;
let sending = false;
let loadingAttempts = false;
let currentStatus = null;
let pollTimer;

function readId(key) {
    const value = Number(query.get(key));
    return Number.isSafeInteger(value) && value > 0 ? value : null;
}

function showTab(selectedTab) {
    for (const tab of document.querySelectorAll('[role="tab"]')) {
        const selected = tab === selectedTab;
        tab.classList.toggle('active', selected);
        tab.setAttribute('aria-selected', String(selected));
        tab.tabIndex = selected ? 0 : -1;
        element(tab.getAttribute('aria-controls')).hidden = !selected;
    }
}

function initPanels() {
    for (const panel of ['left', 'middle']) {
        const toggle = element(`toggle-${panel}`);
        toggle.addEventListener('click', () => {
            const collapsed = element(`${panel}-panel`).classList.toggle('is-collapsed');
            toggle.classList.toggle('collapsed', collapsed);
            toggle.setAttribute('aria-expanded', String(!collapsed));
            if (panel === 'middle') element('right-panel').classList.toggle('is-expanded', collapsed);
        });
    }

    const tabs = [element('description-tab'), element('attempts-tab')];
    tabs.forEach((tab) => {
        tab.addEventListener('click', () => showTab(tab));
        tab.addEventListener('keydown', (event) => {
            if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
            event.preventDefault();
            const nextTab = event.key === 'Home' ? tabs[0]
                : event.key === 'End' ? tabs[1] : tabs.find((candidate) => candidate !== tab);
            showTab(nextTab);
            nextTab.focus();
        });
    });
    if (attemptToReveal) showTab(element('attempts-tab'));
}

function updateLineNumbers() {
    const editor = element('code-editor');
    const lineNumbers = element('line-numbers');
    lineNumbers.textContent = editor.value.split('\n').map((_, index) => index + 1).join('\n');
    lineNumbers.scrollTop = editor.scrollTop;
}

function initializeEditor() {
    if (!problemReady || !attemptsReady || editorEdited) return;

    element('code-editor').value = latestAttemptCode ?? starterCode;
    updateLineNumbers();
}

function restoreDraft() {
    if (draftKey === null) return;

    try {
        const draft = localStorage.getItem(draftKey);
        if (draft === null) return;
        element('code-editor').value = draft;
        editorEdited = true;
        updateLineNumbers();
    } catch {
        // A blocked local store still allows editing and server-side submissions.
    }
}

function saveDraft(event) {
    editorEdited = true;
    updateLineNumbers();
    if (draftKey === null) return;

    try {
        localStorage.setItem(draftKey, event.currentTarget.value);
    } catch {
        // Keep the current editor contents when the draft cannot be saved.
    }
}

function clearSubmittedDraft(code) {
    if (draftKey === null || element('code-editor').value !== code) return;

    try {
        if (localStorage.getItem(draftKey) === code) localStorage.removeItem(draftKey);
    } catch {
        // A successful submission remains available in the attempt history.
    }
}

function renderSidebar(problems, progress) {
    const list = element('problems-list');
    if (!problems.length) {
        list.textContent = 'В вашей группе пока нет задач.';
        return;
    }

    const percentage = progress.total ? Math.round(100 * progress.accepted / progress.total) : 0;
    element('progress-count').textContent = `${progress.accepted}/${progress.total}`;
    element('progress-fill').style.width = `${percentage}%`;
    element('progress-bar').setAttribute('aria-valuenow', percentage);
    list.replaceChildren(...problems.map((problem) => {
        const link = document.createElement('a');
        link.href = taskUrl(problem.id);
        link.className = 'problem-item';
        if (problem.id === problemId) {
            link.classList.add('active');
            link.setAttribute('aria-current', 'page');
        }

        const name = document.createElement('span');
        name.className = 'problem-item-name';
        name.textContent = problem.title;
        const status = document.createElement('span');
        const taskStatus = taskStatuses[problem.status] || taskStatuses.NOT_STARTED;
        status.className = `problem-item-diff ${taskStatus.style}`;
        status.textContent = taskStatus.label;
        if (taskStatus.detail) status.title = taskStatus.detail;
        link.append(name, status);
        return link;
    }));
}

async function loadSidebar() {
    try {
        const response = await apiFetch('/dashboard');
        if (!response.ok) throw new Error(await responseError(response, 'Не удалось загрузить список задач.'));

        const dashboard = await response.json();
        const problems = dashboard.topics.flatMap((topic) => topic.problem);
        if (!query.has('id') && !problemId && problems.length) {
            problemId = problems[0].id;
            window.history.replaceState(null, '', taskUrl(problemId));
            openTask();
        }
        if (!query.has('id') && !problemId) {
            element('problem-title').textContent = 'В вашей группе пока нет задач.';
            element('attempts-message').textContent = 'Выберите задачу, чтобы открыть попытки.';
        }
        renderSidebar(problems, dashboard.progress);
    } catch (error) {
        element('problems-list').textContent = error.message;
        if (!problemId && !query.has('id')) {
            element('problem-title').textContent = 'Не удалось загрузить задачи.';
            element('attempts-message').textContent = '';
        }
    }
}

function renderExamples(examples) {
    if (!examples.length) return;

    function showExample(example) {
        const input = element('example-input');
        const output = element('example-output');
        input.textContent = example.input_data || 'Нет входных данных';
        output.textContent = example.output_data || 'Пустой вывод';
        input.classList.toggle('example-empty', example.input_data === '');
        output.classList.toggle('example-empty', example.output_data === '');
    }

    if (examples.length > 1) {
        const switcher = element('example-switcher');
        switcher.replaceChildren(...examples.map((example, index) => {
            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = `Пример ${index + 1}`;
            button.setAttribute('aria-controls', 'example-data');
            button.setAttribute('aria-pressed', String(index === 0));
            button.addEventListener('click', () => {
                switcher.querySelector('[aria-pressed="true"]').setAttribute('aria-pressed', 'false');
                button.setAttribute('aria-pressed', 'true');
                showExample(example);
            });
            return button;
        }));
        switcher.hidden = false;
    }

    showExample(examples[0]);
    element('task-examples').hidden = false;
}

async function loadProblem() {
    try {
        const response = await apiFetch(`/problems/${problemId}`);
        if (!response.ok) throw new Error(await responseError(response, 'Не удалось загрузить условие.'));

        const problem = await response.json();
        element('problem-badge').textContent = [`Задача №${problem.id}`, problem.difficulty].filter(Boolean).join(' / ');
        element('problem-title').textContent = problem.title;
        element('problem-description').textContent = problem.description || 'Условие пока отсутствует.';
        renderExamples(problem.examples ?? []);
        document.title = `${problem.title} / Алгоритмы`;
        starterCode = problem.starter_code ?? '';
        problemReady = true;
        initializeEditor();
        element('code-editor').disabled = false;
    } catch (error) {
        element('problem-title').textContent = error.message;
    }
    updateSubmitButton();
}

function renderAttempt(attempt, open) {
    const fragment = element('attempt-template').content.cloneNode(true);
    const details = fragment.querySelector('details');
    details.id = `attempt-${attempt.id}`;
    details.open = open;
    details.dataset.status = attempt.status;
    fragment.querySelector('.attempt-verdict').textContent = verdictLabels[attempt.status] || attempt.status;
    if (attempt.send_time) {
        const date = new Date(attempt.send_time);
        if (Number.isFinite(date.getTime())) {
            const time = fragment.querySelector('time');
            time.dateTime = attempt.send_time;
            time.textContent = dateFormat.format(date);
        }
    }
    fragment.querySelector('.attempt-speed').textContent = attempt.speed == null ? '—' : `${numberFormat.format(attempt.speed)} мс`;
    fragment.querySelector('.attempt-memory').textContent = attempt.memory == null ? '—' : `${numberFormat.format(attempt.memory)} МБ`;

    for (const field of ['output', 'code']) {
        const value = field === 'code' ? attempt.input_code : attempt.output;
        if (value == null) continue;
        const section = fragment.querySelector(`.attempt-${field}`);
        section.hidden = false;
        section.querySelector('pre').textContent = value || 'Пусто';
    }

    const reviews = fragment.querySelector('.attempt-reviews');
    for (const review of [...attempt.reviews].reverse()) {
        const card = element('review-template').content.cloneNode(true);
        card.querySelector('h3').textContent = review.status === 'ACCEPTED' ? 'Преподаватель зачёл решение' : 'Преподаватель вернул решение на доработку';
        card.querySelector('p').textContent = review.comment;
        reviews.append(card);
    }
    return fragment;
}

function renderAttempts(attempts) {
    const list = element('attempts-list');
    const openIds = new Set(Array.from(list.querySelectorAll('details[open]'), (card) => card.id));
    const initialId = attemptToReveal ?? (list.children.length ? null : attempts[0]?.id);
    list.replaceChildren(...attempts.map((attempt) => {
        const open = attempt.id === initialId || openIds.has(`attempt-${attempt.id}`);
        return renderAttempt(attempt, open);
    }));

    if (attemptToReveal) {
        const target = element(`attempt-${attemptToReveal}`);
        if (target) {
            target.scrollIntoView({ block: 'nearest' });
            attemptToReveal = null;
        }
    }
}

function updateSubmitButton() {
    element('submit-btn').disabled = !problemReady || !attemptsReady || sending || loadingAttempts || currentStatus === 'PENDING';
}

function showSubmissionMessage(message) {
    const status = element('submission-message');
    if (status.textContent !== message) status.textContent = message;
}

async function refreshAttempts(refreshSidebar = false) {
    if (!problemId || loadingAttempts) return;
    clearTimeout(pollTimer);
    loadingAttempts = true;
    const refreshButton = element('refresh-attempts');
    const message = element('attempts-message');
    refreshButton.disabled = true;
    updateSubmitButton();

    try {
        const response = await apiFetch(`/problems/${problemId}/attempts`);
        if (!response.ok) {
            if ([401, 403, 404].includes(response.status)) currentStatus = null;
            throw new Error(await responseError(response, 'Не удалось загрузить попытки.'));
        }

        const history = await response.json();
        const wasPending = currentStatus === 'PENDING';
        currentStatus = history.current_status;
        if (!attemptsReady) {
            latestAttemptCode = history.latest_attempt?.input_code ?? null;
            attemptsReady = true;
            initializeEditor();
            showSubmissionMessage('');
        }
        renderAttempts(history.attempts);
        message.textContent = history.attempts.length ? '' : 'Вы ещё не отправляли решения.';

        if (currentStatus === 'PENDING') {
            showSubmissionMessage('Решение проверяется…');
        } else if (wasPending) {
            showSubmissionMessage(currentStatus ? verdictLabels[currentStatus] || currentStatus : '');
        }
        if (refreshSidebar || wasPending && currentStatus !== 'PENDING') loadSidebar();
    } catch (error) {
        message.textContent = error.message;
        if (!attemptsReady) showSubmissionMessage('Не удалось загрузить историю. Обновите её во вкладке «Попытки».');
    } finally {
        loadingAttempts = false;
        refreshButton.disabled = sending;
        updateSubmitButton();
        if (currentStatus === 'PENDING') pollTimer = setTimeout(refreshAttempts, 1500);
    }
}

async function sendSolution() {
    if (element('submit-btn').disabled) return;
    const editor = element('code-editor');
    const submittedCode = editor.value;
    if (!submittedCode.trim()) {
        showSubmissionMessage('Введите код решения.');
        editor.focus();
        return;
    }

    sending = true;
    element('refresh-attempts').disabled = true;
    updateSubmitButton();
    showSubmissionMessage('Отправляем решение…');

    try {
        const response = await apiFetch('/submissions', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ problem_id: problemId, input_code: submittedCode }),
        });
        if (!response.ok) throw new Error(await responseError(response, 'Не удалось отправить решение.'));

        const attempt = await response.json();
        clearSubmittedDraft(submittedCode);
        currentStatus = attempt.status;
        showSubmissionMessage(verdictLabels[attempt.status] || attempt.status);
        attemptToReveal = attempt.id;
        showTab(element('attempts-tab'));
        await refreshAttempts(attempt.status !== 'PENDING');
    } catch (error) {
        showSubmissionMessage(error.message);
    } finally {
        sending = false;
        element('refresh-attempts').disabled = loadingAttempts;
        updateSubmitButton();
    }
}

function openTask() {
    if (student.sub != null) draftKey = `algorithms:draft:${student.sub}:${problemId}`;
    restoreDraft();
    loadProblem();
    refreshAttempts();
}

const student = requireRole('STUDENT');
if (student) {
    initPanels();
    const editor = element('code-editor');
    editor.addEventListener('input', saveDraft);
    editor.addEventListener('scroll', () => {
        element('line-numbers').scrollTop = editor.scrollTop;
    });
    element('submit-btn').addEventListener('click', sendSolution);
    element('refresh-attempts').addEventListener('click', () => refreshAttempts(true));
    renderProfile(element('profile-avatar'), element('profile-avatar'));
    loadSidebar();

    if (problemId) {
        openTask();
    } else if (query.has('id')) {
        element('problem-title').textContent = 'Некорректный номер задачи.';
        element('attempts-message').textContent = 'Выберите задачу из списка.';
    }
}
