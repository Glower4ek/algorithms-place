import { apiFetch, logout, requireRole, responseError } from './api.js';

const $ = id => document.getElementById(id);
const catalog = { groups: [], problems: [], topics: [] };
const dateFormat = new Intl.DateTimeFormat('ru', { dateStyle: 'short', timeStyle: 'short' });
const numberFormat = new Intl.NumberFormat('ru');
const reservedTemplateNames = new Set([
    'False', 'None', 'True', 'and', 'as', 'assert', 'async', 'await', 'break', 'class',
    'continue', 'def', 'del', 'elif', 'else', 'except', 'finally', 'for', 'from',
    'global', 'if', 'import', 'in', 'is', 'lambda', 'nonlocal', 'not', 'or', 'pass',
    'raise', 'return', 'try', 'while', 'with', 'yield', '__debug__', 'input',
]);

const difficulties = {
    EASY: ['Лёгкая', 'ok'],
    MEDIUM: ['Средняя', 'warn'],
    HARD: ['Сложная', 'err'],
};

const verdicts = {
    PENDING: ['Тестируется', 'warn'],
    ACCEPTED: ['Тесты пройдены', 'ok'],
    ERROR: ['Ошибка тестирования', 'err'],
    'Time Limit Exception': ['Превышен лимит времени', 'err'],
    'Runtime Error': ['Ошибка выполнения', 'err'],
    'Wrong Answer': ['Неверный ответ', 'err'],
};

const reviewVerdicts = {
    ACCEPTED: ['Зачтено', 'ok'],
    INCORRECT: ['На доработку', 'err'],
};

let selectedAttempt = null;
let reviewRequest = 0;
let reviewPending = false;
let reviewGroupId = '';
let problemGroupId = '';
let problemEdit = null;

async function request(path, fallback, options) {
    const response = await apiFetch(path, options);
    if (!response.ok) throw new Error(await responseError(response, fallback));
    return response.json();
}

function post(path, data, fallback) {
    return request(path, fallback, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
    });
}

function showMessage(id, message, type = 'error') {
    const element = $(id);
    element.textContent = message;
    element.className = `form-msg ${message ? type : 'hidden'}`;
}

function emptyState(list, message) {
    const element = document.createElement('p');
    element.className = 'empty-state';
    element.textContent = message;
    list.replaceChildren(element);
}

function selectItems(select, items, label, placeholder, value = select.value) {
    select.replaceChildren(new Option(placeholder, ''));
    for (const item of items) select.add(new Option(label(item), item.id));
    if (items.some(item => String(item.id) === String(value))) select.value = value;
}

function setBadge(element, [label, style]) {
    element.textContent = label;
    element.className = `badge badge-${style}`;
}

function listItem(title, subtitle, action, badge) {
    const row = document.createElement('button');
    row.type = 'button';
    row.className = 'list-item';
    row.addEventListener('click', action);

    const main = document.createElement('span');
    main.className = 'list-item-main';
    const itemTitle = document.createElement('span');
    itemTitle.className = 'list-item-title';
    itemTitle.textContent = title;
    const itemSubtitle = document.createElement('span');
    itemSubtitle.className = 'list-item-sub';
    itemSubtitle.textContent = subtitle;
    main.append(itemTitle, itemSubtitle);
    row.append(main);

    if (badge) {
        const element = document.createElement('span');
        setBadge(element, badge);
        row.append(element);
    }
    return row;
}

function openTab(tab) {
    for (const button of document.querySelectorAll('.nav-tab')) {
        const active = button.dataset.tab === tab;
        button.classList.toggle('active', active);
        if (active) button.setAttribute('aria-current', 'true');
        else button.removeAttribute('aria-current');
        $(`tab-${button.dataset.tab}`).classList.toggle('hidden', !active);
    }
}

function reviewScope() {
    return $('review-scope').value;
}

function updateReviewGroups() {
    const byProblem = reviewScope() === 'problem';
    selectItems($('review-group-id'), catalog.groups, group => group.name,
        byProblem ? 'Все группы' : 'Выберите группу', byProblem ? problemGroupId : reviewGroupId);
    if (!byProblem && !$('review-group-id').value && catalog.groups.length) {
        reviewGroupId = String(catalog.groups[0].id);
        $('review-group-id').value = reviewGroupId;
    }
}

function updateTestInputFormat() {
    const problemId = $('test-problem-id').value;
    const problem = catalog.problems.find(item => String(item.id) === problemId);
    const commaSeparated = problem?.input_format === 'CSV';
    const hint = $('test-input-format-hint');
    hint.hidden = !problem;
    hint.textContent = commaSeparated
        ? 'Введите значения через запятую в одной строке. Каждый input() прочитает одно значение.'
        : 'Ввод передаётся программе с указанными переносами строк.';
    $('test-input').placeholder = commaSeparated ? '1, 2' : '';
}

function updateProblemTopicRequirement() {
    const select = $('problem-topic-id');
    const hasTopic = catalog.topics.some(topic => topic.id === problemEdit?.problem?.topic_id);
    select.required = !problemEdit || hasTopic;
    if (select.options[0]) select.options[0].textContent = select.required ? 'Выберите тему' : 'Без темы';
}

function renderCatalogs(failed = []) {
    const problemLabel = problem => problem.title;
    const nameLabel = item => item.name;
    selectItems($('problem-topic-id'), catalog.topics, nameLabel, 'Выберите тему');
    updateProblemTopicRequirement();
    selectItems($('link-group-id'), catalog.groups, nameLabel, 'Выберите группу');
    for (const id of ['link-problem-id', 'test-problem-id', 'review-problem-id']) {
        selectItems($(id), catalog.problems, problemLabel, 'Выберите задачу');
    }
    updateTestInputFormat();
    updateReviewGroups();

    $('stat-groups').textContent = failed.includes('groups') ? '—' : catalog.groups.length;
    $('stat-problems').textContent = failed.includes('problems') ? '—' : catalog.problems.length;

    const problemList = $('teacher-problems-list');
    if (catalog.problems.length) {
        const topicNames = new Map(catalog.topics.map(topic => [topic.id, topic.name]));
        problemList.replaceChildren(...catalog.problems.map(problem => {
            const row = document.createElement('div');
            row.className = 'problem-list-row';
            const review = listItem(
                problem.title,
                topicNames.get(problem.topic_id) ?? '',
                () => openProblemReview(problem.id),
                difficulties[problem.difficulty] ?? [problem.difficulty, 'neutral'],
            );
            const edit = document.createElement('button');
            edit.type = 'button';
            edit.className = 'btn-secondary';
            edit.id = `edit-problem-${problem.id}`;
            edit.dataset.problemEdit = '';
            edit.textContent = 'Редактировать';
            edit.setAttribute('aria-label', `Редактировать: ${problem.title}`);
            edit.addEventListener('click', () => startProblemEdit(problem.id));
            row.append(review, edit);
            return row;
        }));
        updateProblemEditButtons();
    } else {
        emptyState(problemList, failed.includes('problems') ? 'Не удалось загрузить задачи' : 'В банке пока нет задач');
    }

    const groupList = $('teacher-groups-list');
    if (catalog.groups.length) {
        groupList.replaceChildren(...catalog.groups.map(group => listItem(
            group.name, `Код приглашения: ${group.invite_code}`, () => openGroupReview(group.id),
        )));
    } else {
        emptyState(groupList, failed.includes('groups') ? 'Не удалось загрузить группы' : 'Учебных групп пока нет');
    }
}

async function loadCatalogs() {
    const endpointNames = Object.keys(catalog);
    const results = await Promise.allSettled(endpointNames.map(key => request(`/${key}`, 'Не удалось загрузить данные')));
    const failed = [];
    for (const [index, result] of results.entries()) {
        const key = endpointNames[index];
        if (result.status === 'fulfilled') catalog[key] = result.value;
        else failed.push(key);
    }
    renderCatalogs(failed);
    const labels = { groups: 'группы', problems: 'задачи', topics: 'темы' };
    showMessage('catalog-msg', failed.length ? `Не удалось загрузить ${failed.map(key => labels[key]).join(', ')}.` : '');
}

function bindForm(formId, messageId, submit) {
    $(formId).addEventListener('submit', async event => {
        event.preventDefault();
        const button = event.submitter ?? $(formId).querySelector('button[type="submit"]');
        button.disabled = true;
        showMessage(messageId, '');
        try {
            showMessage(messageId, await submit(), 'success');
        } catch (error) {
            showMessage(messageId, error.message);
        } finally {
            button.disabled = false;
        }
    });
}

function rememberCatalogItem(key, item) {
    catalog[key].push(item);
    renderCatalogs();
}

function readProblemFields() {
    const description = $('problem-description').value.trim();
    const starterCode = $('problem-starter-code').value;
    const topicId = $('problem-topic-id').value;
    return {
        title: $('problem-title').value.trim(),
        description: description || null,
        difficulty: $('problem-difficulty').value,
        starter_code: starterCode.trim() ? starterCode : null,
        input_format: $('problem-input-format').value,
        ...(topicId ? { topic_id: Number(topicId) } : {}),
    };
}

function updateProblemEditButtons() {
    for (const button of document.querySelectorAll('[data-problem-edit]')) {
        button.disabled = problemEdit !== null || $('problem-fields').disabled;
    }
}

function updateProblemFormMode() {
    const editing = problemEdit !== null;
    const loading = editing && problemEdit.problem === null;
    $('problem-form-title').textContent = editing ? 'Редактирование задачи' : 'Новая задача';
    $('save-problem').textContent = editing ? 'Сохранить изменения' : 'Создать задачу';
    $('save-problem').disabled = loading;
    $('cancel-problem-edit').hidden = !editing;
    $('problem-fields').disabled = loading;
    $('problem-description').required = !editing;
    updateProblemTopicRequirement();
    updateProblemEditButtons();
}

function finishProblemEdit() {
    const edit = problemEdit;
    if (!edit) return;

    problemEdit = null;
    $('problem-difficulty').querySelector('[data-legacy-difficulty]')?.remove();
    for (const [field, value] of edit.creationValues) field.value = value;
    updateProblemFormMode();
    showMessage('create-problem-msg', '');
}

function populateProblemForm(problem) {
    $('problem-title').value = problem.title;
    $('problem-description').value = problem.description ?? '';
    $('problem-topic-id').value = problem.topic_id ?? '';
    $('problem-input-format').value = problem.input_format ?? 'RAW';

    const difficulty = $('problem-difficulty');
    if (problem.difficulty && !Object.hasOwn(difficulties, problem.difficulty)) {
        const option = new Option(problem.difficulty, problem.difficulty);
        option.dataset.legacyDifficulty = '';
        difficulty.add(option);
    }
    difficulty.value = problem.difficulty;

    const starter = problem.starter_code ?? '';
    $('problem-starter-code').value = starter;
    const variables = [...starter.matchAll(/^([_\p{XID_Start}]\p{XID_Continue}*) = (input\(\)|int\(input\(\)\))$/gmu)];
    $('starter-input-names').value = variables.map(([, name]) => name).join(', ');
    $('starter-value-type').value = variables.length && variables.every(([, , reader]) => reader === 'int(input())')
        ? 'INTEGER' : 'STRING';
}

async function startProblemEdit(problemId) {
    if (problemEdit || $('problem-fields').disabled) return;

    const form = $('create-problem-form');
    const edit = {
        id: problemId,
        problem: null,
        initialValues: null,
        creationValues: Array.from(form.querySelectorAll('input, select, textarea'), field => [field, field.value]),
    };
    problemEdit = edit;
    form.reset();
    updateProblemFormMode();
    showMessage('create-problem-msg', 'Загружаем задачу…', 'notice');
    $('problem-form-title').scrollIntoView({ block: 'nearest' });

    try {
        const problem = await request(`/problems/${problemId}`, 'Не удалось загрузить задачу');
        if (problemEdit !== edit) return;
        edit.problem = problem;
        populateProblemForm(problem);
        edit.initialValues = readProblemFields();
        updateProblemFormMode();
        showMessage('create-problem-msg', '');
        $('problem-title').focus();
    } catch (error) {
        if (problemEdit !== edit) return;
        finishProblemEdit();
        showMessage('create-problem-msg', error.message);
    }
}

function fillStarterCode() {
    const inputNames = $('starter-input-names');
    const names = (inputNames.value.trim() || 'value').split(',').map(name => name.trim());
    const normalizedNames = names.map(name => name.normalize('NFKC'));
    const invalidName = names.some(name => !/^[_\p{XID_Start}]\p{XID_Continue}*$/u.test(name));
    const integers = $('starter-value-type').value === 'INTEGER';
    if (invalidName || normalizedNames.some(name => reservedTemplateNames.has(name) || (integers && name === 'int'))
        || new Set(normalizedNames).size !== names.length) {
        const reserved = integers ? 'Имена input и int используются для чтения чисел.' : 'Имя input используется для чтения.';
        showMessage('create-problem-msg', `Укажите разные имена переменных Python через запятую. ${reserved}`);
        inputNames.focus();
        return;
    }

    const editor = $('problem-starter-code');
    const reader = integers ? 'int(input())' : 'input()';
    const lines = names.map(name => `${name} = ${reader}`);
    editor.value = [...lines, '', '# Напишите решение здесь', ''].join('\n');
    $('problem-input-format').value = names.length > 1 ? 'CSV' : 'RAW';
    editor.focus();
    editor.setSelectionRange(editor.value.length, editor.value.length);
    showMessage('create-problem-msg', '');
}

async function saveProblem() {
    const edit = problemEdit;
    const values = readProblemFields();
    if (!values.title || (!edit && !values.description)) throw new Error('Укажите название и условие задачи.');

    const changes = edit && Object.fromEntries(
        Object.entries(values).filter(([key, value]) => value !== edit.initialValues[key]),
    );
    if (edit && !Object.keys(changes).length) return 'Задача уже сохранена.';
    if (edit && Object.hasOwn(changes, 'starter_code')) changes.input_format = values.input_format;

    $('problem-fields').disabled = true;
    $('cancel-problem-edit').disabled = true;
    updateProblemEditButtons();
    try {
        if (edit) {
            const problem = await request(`/problems/${edit.id}`, 'Не удалось сохранить изменения', {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(changes),
            });
            catalog.problems = catalog.problems.map(item => item.id === problem.id ? problem : item);
            finishProblemEdit();
            renderCatalogs();
            $('test-problem-id').value = problem.id;
            updateTestInputFormat();
            return 'Изменения сохранены.';
        }

        const problem = await post('/problems/create', values, 'Не удалось создать задачу');
        $('problem-title').value = '';
        $('problem-description').value = '';
        $('starter-input-names').value = '';
        $('starter-value-type').value = 'STRING';
        $('problem-starter-code').value = '';
        $('problem-input-format').value = 'RAW';
        rememberCatalogItem('problems', problem);
        $('test-problem-id').value = problem.id;
        updateTestInputFormat();
        $('link-problem-id').value = problem.id;
        return 'Задача создана.';
    } finally {
        $('problem-fields').disabled = false;
        $('cancel-problem-edit').disabled = false;
        updateProblemEditButtons();
    }
}

function bindManagementForms() {
    $('fill-starter-code').addEventListener('click', fillStarterCode);
    $('test-problem-id').addEventListener('change', updateTestInputFormat);
    $('cancel-problem-edit').addEventListener('click', () => {
        const id = problemEdit?.id;
        finishProblemEdit();
        $(`edit-problem-${id}`)?.focus();
    });
    bindForm('create-problem-form', 'create-problem-msg', saveProblem);

    bindForm('create-topic-form', 'create-topic-msg', async () => {
        const name = $('topic-name').value.trim();
        if (!name) throw new Error('Введите название темы.');
        const topic = await post('/topics', { name }, 'Не удалось создать тему');
        $('topic-name').value = '';
        rememberCatalogItem('topics', topic);
        $('problem-topic-id').value = topic.id;
        return 'Тема создана.';
    });

    bindForm('create-test-form', 'create-test-msg', async () => {
        const problemId = $('test-problem-id').value;
        const publicExample = $('test-public-example');
        const isPublic = publicExample.checked;
        await post(`/problems/${problemId}/tests`, {
            input_data: $('test-input').value,
            output_data: $('test-output').value,
            is_hidden: !isPublic,
        }, 'Не удалось добавить тест');
        $('test-input').value = '';
        $('test-output').value = '';
        publicExample.checked = false;
        return isPublic ? 'Тест добавлен в примеры.' : 'Скрытый тест добавлен.';
    });

    bindForm('create-group-form', 'create-group-msg', async () => {
        const name = $('group-name').value.trim();
        if (!name) throw new Error('Введите название группы.');
        const group = await post('/groups', { name }, 'Не удалось создать группу');
        $('group-name').value = '';
        rememberCatalogItem('groups', group);
        $('link-group-id').value = group.id;
        return `Группа создана. Код приглашения: ${group.invite_code}.`;
    });

    bindForm('link-problem-form', 'link-problem-msg', async () => {
        await post('/problems/link', {
            group_id: Number($('link-group-id').value),
            problem_id: Number($('link-problem-id').value),
            deadline: $('link-deadline').value || null,
        }, 'Не удалось назначить задачу');
        return 'Задача назначена.';
    });
}

function openGroupReview(groupId) {
    reviewGroupId = String(groupId);
    $('review-scope').value = 'group';
    openReviewTab();
}

function openProblemReview(problemId, groupId = '') {
    problemGroupId = String(groupId);
    $('review-problem-id').value = problemId;
    $('review-scope').value = 'problem';
    openReviewTab();
}

function openReviewTab() {
    openTab('reviews');
    updateReviewFilters();
    loadReviewScope();
}

function updateReviewFilters() {
    $('review-student-filter').classList.toggle('hidden', reviewScope() !== 'student');
    $('review-problem-filter').classList.toggle('hidden', reviewScope() !== 'problem');
    updateReviewGroups();
}

function setReviewHeading(title = '', subtitle = '') {
    $('review-list-title').textContent = title;
    $('review-list-title').classList.toggle('hidden', !title);
    $('review-list-meta').textContent = subtitle;
    $('review-list-meta').classList.toggle('hidden', !subtitle);
}

function renderGroup({ group_id, group_name, students, problems }) {
    setReviewHeading(group_name, `Студентов: ${students.length} · Назначено задач: ${problems.length}`);
    const list = $('submissions-list');
    const entries = [];
    if (students.length) {
        entries.push(...students.map(student => listItem(
            student.student_name,
            `${student.email} · Зачтено задач: ${student.solved_problems_count} · Попыток: ${student.total_submissions}`,
            () => {
                $('review-scope').value = 'student';
                updateReviewFilters();
                loadReviewScope(student.student_id);
            },
        )));
    }
    if (problems.length) {
        const heading = document.createElement('h4');
        heading.className = 'list-heading';
        heading.textContent = 'Назначенные задачи';
        entries.push(heading, ...problems.map(problem => listItem(
            problem.title, '', () => openProblemReview(problem.id, group_id),
            difficulties[problem.difficulty] ?? [problem.difficulty, 'neutral'],
        )));
    }
    if (entries.length) list.replaceChildren(...entries);
    else emptyState(list, 'В группе пока нет студентов и назначенных задач');
}

function latestReview(attempt) {
    return attempt.reviews.at(-1);
}

function attemptBadge(attempt) {
    const review = latestReview(attempt);
    return reviewVerdicts[review?.status] ?? verdicts[attempt.status] ?? [attempt.status, 'neutral'];
}

function attemptDate(value) {
    const date = new Date(value);
    return Number.isNaN(date.valueOf()) ? '' : dateFormat.format(date);
}

function renderAttempts({ submissions }, scope) {
    const list = $('submissions-list');
    if (!submissions.length) {
        emptyState(list, 'Отправленных решений пока нет');
        return;
    }
    list.replaceChildren(...submissions.map(attempt => {
        const name = scope === 'student' ? attempt.problem_title : attempt.student_name;
        const row = listItem(name, `Решение №${attempt.submission_id} · ${attemptDate(attempt.send_time)}`,
            () => selectAttempt(attempt, row, name), attemptBadge(attempt));
        row.setAttribute('aria-pressed', 'false');
        return row;
    }));
}

async function loadReviewScope(studentId = $('review-student-id').value) {
    const requestId = ++reviewRequest;
    const scope = reviewScope();
    const groupId = $('review-group-id').value;
    const problemId = $('review-problem-id').value;
    const list = $('submissions-list');
    selectAttempt(null);
    setReviewHeading();
    emptyState(list, 'Загружаем данные…');
    try {
        if (scope === 'problem') {
            if (!problemId) {
                emptyState(list, 'Выберите задачу');
                return;
            }
            const query = groupId ? `?group_id=${groupId}` : '';
            const data = await request(`/teacher/problems/${problemId}${query}`, 'Не удалось загрузить решения по задаче');
            if (requestId !== reviewRequest) return;
            setReviewHeading(data.problem_title);
            renderAttempts(data, scope);
            return;
        }

        if (!groupId) {
            selectItems($('review-student-id'), [], student => student.name, 'Нет студентов');
            emptyState(list, 'Выберите группу');
            return;
        }
        if (scope === 'student') $('review-student-id').disabled = true;
        const group = await request(`/teacher/groups/${groupId}`, 'Не удалось загрузить группу');
        if (requestId !== reviewRequest) return;
        if (scope === 'group') {
            renderGroup(group);
            return;
        }

        const eligibleStudents = group.students.map(student => ({ id: student.student_id, name: student.student_name }));
        const select = $('review-student-id');
        selectItems(select, eligibleStudents, student => student.name, 'Выберите студента', studentId);
        if (!select.value && eligibleStudents.length) select.value = eligibleStudents[0].id;
        select.disabled = false;
        if (!select.value) {
            emptyState(list, 'В группе пока нет студентов');
            return;
        }

        const data = await request(`/teacher/students/${select.value}`, 'Не удалось загрузить карточку студента');
        if (requestId !== reviewRequest) return;
        setReviewHeading(data.student_name, `${data.email} · ${group.group_name}`);
        renderAttempts(data, scope);
    } catch (error) {
        if (requestId !== reviewRequest) return;
        emptyState(list, error.message);
    } finally {
        if (requestId === reviewRequest) $('review-student-id').disabled = false;
    }
}

function updateReviewButtons() {
    const disabled = reviewPending || !selectedAttempt || selectedAttempt.attempt.status === 'PENDING';
    $('review-comment').disabled = disabled;
    for (const button of $('review-form').querySelectorAll('button')) button.disabled = disabled;
}

function selectAttempt(attempt, row, name) {
    if (selectedAttempt) {
        selectedAttempt.row.classList.remove('selected');
        selectedAttempt.row.setAttribute('aria-pressed', 'false');
    }
    selectedAttempt = attempt ? { attempt, row } : null;
    $('selected-submission').classList.toggle('hidden', !attempt);
    showMessage('review-msg', '');
    updateReviewButtons();
    if (!attempt) {
        $('review-sub-title').textContent = 'Просмотр решения';
        $('review-sub-meta').textContent = 'Выберите решение из списка';
        return;
    }

    row.classList.add('selected');
    row.setAttribute('aria-pressed', 'true');
    $('review-sub-title').textContent = `Решение №${attempt.submission_id}`;
    const details = [name, attemptDate(attempt.send_time)];
    if (attempt.speed != null) details.push(`${numberFormat.format(attempt.speed)} мс`);
    if (attempt.memory != null) details.push(`${numberFormat.format(attempt.memory)} МБ`);
    $('review-sub-meta').textContent = details.filter(Boolean).join(' · ');
    setBadge($('review-sub-status'), verdicts[attempt.status] ?? [attempt.status, 'neutral']);
    $('review-code-view').textContent = attempt.input_code;
    $('review-output-view').textContent = attempt.output || 'Вывод отсутствует';
    $('review-comment').value = latestReview(attempt)?.comment ?? '';
    if (attempt.status === 'PENDING') showMessage('review-msg', 'Проверка кода ещё выполняется.', 'notice');
}

async function submitReview(event) {
    event.preventDefault();
    const entry = selectedAttempt;
    const status = event.submitter?.value;
    if (!entry || reviewPending || entry.attempt.status === 'PENDING' || !status) return;

    reviewPending = true;
    updateReviewButtons();
    showMessage('review-msg', '');
    try {
        const review = await post('/teacher/reviews', {
            submission_id: entry.attempt.submission_id,
            status,
            comment: $('review-comment').value.trim(),
        }, 'Не удалось сохранить ревью');
        entry.attempt.reviews.push(review);
        setBadge(entry.row.querySelector('.badge'), attemptBadge(entry.attempt));
        if (selectedAttempt?.attempt === entry.attempt) {
            $('review-comment').value = review.comment;
            showMessage('review-msg', `Ревью сохранено. ${reviewVerdicts[review.status][0]}.`, 'success');
        }
    } catch (error) {
        if (selectedAttempt?.attempt === entry.attempt) showMessage('review-msg', error.message);
    } finally {
        reviewPending = false;
        updateReviewButtons();
    }
}

async function loadTeacherProfile() {
    try {
        const profile = await request('/me', 'Не удалось загрузить профиль');
        const nameParts = [profile.last_name, profile.first_name].filter(Boolean);
        if (nameParts.length) {
            $('teacher-name').textContent = nameParts.join(' ');
            $('teacher-avatar').textContent = nameParts.map(name => name[0]).join('').toLocaleUpperCase('ru');
        }
    } catch {
        // Keep the role label when the profile is unavailable.
    }
}

async function start() {
    $('logout-btn').addEventListener('click', logout);
    bindManagementForms();
    loadTeacherProfile();
    for (const button of document.querySelectorAll('.nav-tab')) {
        button.addEventListener('click', () => {
            if (button.dataset.tab === 'reviews') openReviewTab();
            else openTab(button.dataset.tab);
        });
    }
    $('refresh-problems-btn').addEventListener('click', loadCatalogs);
    $('review-filter-form').addEventListener('submit', event => {
        event.preventDefault();
        loadReviewScope();
    });
    $('review-scope').addEventListener('change', () => {
        updateReviewFilters();
        loadReviewScope();
    });
    $('review-group-id').addEventListener('change', event => {
        if (reviewScope() === 'problem') problemGroupId = event.target.value;
        else reviewGroupId = event.target.value;
        loadReviewScope('');
    });
    $('review-problem-id').addEventListener('change', () => loadReviewScope());
    $('review-student-id').addEventListener('change', () => loadReviewScope());
    $('review-form').addEventListener('submit', submitReview);
    await loadCatalogs();
    if (!$('tab-reviews').classList.contains('hidden')) loadReviewScope();
}

if (requireRole('TEACHER')) start();
