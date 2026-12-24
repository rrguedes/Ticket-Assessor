/**
 * Ticket Triage — frontend application
 * Plain vanilla JS, no build step required.
 */

const API_BASE = '/triage/tickets';

// ── Element references ────────────────────────────────────────────────────────
const form = document.getElementById('evaluate-form');
const ticketInput = document.getElementById('ticket-id');
const consultarDocumentosInput = document.getElementById('check_documents');
const consultarCasosDeTestesInput = document.getElementById('check_test_cases');
const consultarDefeitosInput = document.getElementById('check_existing_defects');
const submitBtn = document.getElementById('submit-btn');
const btnLabel = document.getElementById('btn-label');
const btnSpinner = document.getElementById('btn-spinner');
const errorMsg = document.getElementById('error-msg');
const cancelEvaluation = document.getElementById('cancel-evaluation');
const evaluationStatus = document.getElementById('evaluation-status');
let activeEvaluation = null;

const resultCard = document.getElementById('result-card');
const scoreCircle = document.getElementById('score-circle');
const scoreRing = document.getElementById('score-ring');
const scoreValue = document.getElementById('score-value');

const resultType = document.getElementById('result-type');
const resultTitle = document.getElementById('result-title');
const resultId = document.getElementById('result-id');
const resultState = document.getElementById('result-state');
const resultFeedback = document.getElementById('result-feedback');
const resultFeedbackHeading = document.getElementById('result-feedback-heading');

const strengthsSection = document.getElementById('strengths-section');
const strengthsList = document.getElementById('strengths-list');
const questionsSection = document.getElementById('questions-section');
const questionsList = document.getElementById('questions-list');
const testCasesSection = document.getElementById('test-cases-section');
const testCaseCoverage = document.getElementById('test-case-coverage');

const requirementsCard = document.getElementById('requirements-card');
const requirementsList = document.getElementById('requirements-list');
const requirementsEmpty = document.getElementById('requirements-empty');

const testCasesCard = document.getElementById('test-cases-card');
const testCasesList = document.getElementById('test-cases-list');
const testCasesEmpty = document.getElementById('test-cases-empty');

const existingDefectsCard = document.getElementById('existing-defects-card');
const existingDefectAnalysis = document.getElementById('existing-defect-analysis');
const existingDefectsList = document.getElementById('existing-defects-list');
const existingDefectsEmpty = document.getElementById('existing-defects-empty');

const historyList = document.getElementById('history-list');
const historyLoading = document.getElementById('history-loading');
const historyTotal = document.getElementById('history-total');
const refreshBtn = document.getElementById('refresh-history-btn');

const resultVerdict = document.getElementById('result-verdict');

// ── Helpers ───────────────────────────────────────────────────────────────────
function scoreClass(score) {
  if (score >= 8) return 'success';
  if (score >= 5) return 'warn';
  return 'danger';
}

function renderScoreCircle(score) {
  const circumference = 2 * Math.PI * 34; // r=34
  const filled = (score / 10) * circumference;
  const offset = circumference - filled;

  scoreRing.style.strokeDashoffset = offset;
  scoreValue.textContent = score.toFixed(1);

  const cls = scoreClass(score);
  scoreCircle.className = `score-circle score-circle--${cls}`;
}

function setLoading(loading) {
  submitBtn.disabled = loading;
  btnLabel.textContent = loading ? 'Analisando…' : 'Analisar Ticket';
  btnSpinner.classList.toggle('hidden', !loading);
  cancelEvaluation.classList.toggle('hidden', !loading);
}

function showError(msg) {
  errorMsg.textContent = msg;
  errorMsg.classList.remove('hidden');
}

function clearError() {
  errorMsg.textContent = '';
  errorMsg.classList.add('hidden');
}

function formatDate(iso) {
  const d = new Date(iso);
  return d.toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
}

// ── Render result ─────────────────────────────────────────────────────────────
function createDetailsToggle(panel, label) {
  panel.hidden = true;
  const toggle = document.createElement('button');
  toggle.type = 'button';
  toggle.className = 'btn btn--ghost btn--sm details-toggle';
  toggle.setAttribute('aria-controls', panel.id);
  function update() {
    toggle.setAttribute('aria-expanded', String(!panel.hidden));
    toggle.textContent = (panel.hidden ? 'Expandir ' : 'Recolher ') + label;
  }
  toggle.addEventListener('click', () => {
    panel.hidden = !panel.hidden;
    update();
  });
  update();
  return toggle;
}

function renderTestCases(cases = null) {
  testCasesList.replaceChildren();
  testCasesCard.classList.toggle('hidden', cases === null);
  if (cases === null) return;

  testCasesEmpty.classList.toggle('hidden', cases.length > 0);
  for (const [index, testCase] of cases.entries()) {
    const item = document.createElement('li');
    item.className = 'test-cases-list__item';

    const title = document.createElement('div');
    title.textContent = `#${testCase.case_id} — ${testCase.title}`;
    item.appendChild(title);

    if (testCase.content?.trim()) {
      const description = document.createElement('p');
      description.id = `test-case-description-${index}`;
      description.className = 'test-cases-list__description';
      description.textContent = testCase.content;
      item.append(createDetailsToggle(description, 'descrição'), description);
    }

    testCasesList.appendChild(item);
  }
}

function renderRequirements(requirements = null) {
  requirementsList.replaceChildren();
  requirementsCard.classList.toggle('hidden', requirements === null);
  if (requirements === null) return;

  requirementsEmpty.classList.toggle('hidden', requirements.length > 0);
  for (const requirement of requirements) {
    const item = document.createElement('li');
    item.className = 'requirements-list__item';

    const source = document.createElement('p');
    source.className = 'requirements-list__source';
    const page = Number.isInteger(requirement.page) && requirement.page >= 0
      ? `Página ${requirement.page + 1}`
      : 'Página não informada';
    source.textContent = `Collection: ${requirement.collection} · ${page}`;

    const content = document.createElement('p');
    content.className = 'requirements-list__content';
    content.textContent = requirement.content;

    item.append(source, content);
    requirementsList.appendChild(item);
  }
}

function analysisNode(value) {
  if (value === null || typeof value !== 'object') {
    const text = document.createElement('p');
    text.textContent = typeof value === 'boolean' ? (value ? 'Sim' : 'Não') : value ?? '—';
    return text;
  }

  const array = Array.isArray(value);
  const group = document.createElement(array ? 'ul' : 'dl');
  for (const [key, child] of Object.entries(value)) {
    if (!array) {
      const label = document.createElement('dt');
      label.textContent = key.replace(/[_-]+/g, ' ').replace(/([a-z])([A-Z])/g, '$1 $2');
      group.appendChild(label);
    }
    const body = document.createElement(array ? 'li' : 'dd');
    body.appendChild(analysisNode(child));
    group.appendChild(body);
  }
  if (!group.childElementCount) group.textContent = 'Nenhum item';
  return group;
}

function renderDefectAnalysis(analysis) {
  existingDefectAnalysis.replaceChildren();
  existingDefectAnalysis.classList.toggle('hidden', !analysis);
  if (!analysis) return;
  let value = analysis;
  if (typeof analysis === 'string') {
    const json = analysis.trim().replace(/^```(?:json)?\s*([\s\S]*?)\s*```$/i, '$1');
    try {
      value = JSON.parse(json);
    } catch {
      // Older evaluations may contain plain text.
    }
  }
  existingDefectAnalysis.appendChild(analysisNode(value));
}

function renderDefects(defects = null, analysis = null) {
  existingDefectsList.replaceChildren();
  existingDefectsCard.classList.toggle(
    'hidden',
    defects === null && !analysis,
  );
  if (defects === null && !analysis) return;

  renderDefectAnalysis(analysis);
  existingDefectsEmpty.classList.toggle('hidden', Boolean(defects?.length));
  for (const [index, defect] of (defects ?? []).entries()) {
    const item = document.createElement('li');
    item.className = 'defects-list__item';

    const link = document.createElement('a');
    link.id = `defect-title-${index}`;
    link.href = defect.url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.textContent = `${defect.project} #${defect.defect_id} — ${defect.title}`;
    item.appendChild(link);

    const meta = document.createElement('p');
    meta.className = 'defects-list__meta';
    const created = defect.created_at && !Number.isNaN(Date.parse(defect.created_at))
      ? formatDate(defect.created_at)
      : 'não informada';
    meta.textContent = `Prioridade ${defect.priority || 'não informada'} · Criação: ${created}`;
    item.appendChild(meta);

    const content = document.createElement('p');
    content.className = 'defects-list__content';
    content.id = `defect-details-${index}`;
    const status = [defect.ticket_type, defect.state].filter(Boolean).join(' · ');
    content.textContent = [status, defect.content].filter(Boolean).join('\n\n');
    if (content.textContent.trim()) {
      const toggle = createDetailsToggle(content, 'detalhes');
      toggle.setAttribute('aria-describedby', link.id);
      item.append(toggle, content);
    }
    existingDefectsList.appendChild(item);
  }
}

function renderResult(data, {
  checkTestCases = false,
  checkDocuments = false,
  checkExistingDefects = false,
} = {}) {
  const requirements = data.consulted_requirements ?? [];
  renderRequirements(checkDocuments || requirements.length ? requirements : null);

  const testCases = data.consulted_test_cases ?? [];
  renderTestCases(checkTestCases || data.test_case_coverage || testCases.length ? testCases : null);
  const defects = data.consulted_defects ?? [];
  renderDefects(
    checkExistingDefects || data.existing_defect_analysis || defects.length
      ? defects
      : null,
    data.existing_defect_analysis,
  );

  resultType.textContent = data.ticket_type || 'Ticket';
  resultTitle.textContent = data.ticket_title || `#${data.ticket_id}`;
  resultId.textContent = `#${data.ticket_id}`;
  resultState.textContent = data.ticket_state || '—';
  resultFeedback.textContent = data.feedback;
  resultVerdict.textContent = data.verdict;

  renderScoreCircle(data.score);

  // Strengths
  strengthsList.innerHTML = '';
  if (data.strengths && data.strengths.length) {
    data.strengths.forEach(s => {
      const li = document.createElement('li');
      li.textContent = s;
      strengthsList.appendChild(li);
    });
    strengthsSection.classList.remove('hidden');
  } else {
    strengthsSection.classList.add('hidden');
  }

  // Additional questions (only when score < 8)
  questionsList.innerHTML = '';
  if (data.additional_questions && data.additional_questions.length && data.score < 8) {
    data.additional_questions.forEach(q => {
      const li = document.createElement('li');
      li.textContent = q;
      questionsList.appendChild(li);
    });
    questionsSection.classList.remove('hidden');
  } else {
    questionsSection.classList.add('hidden');
  }

  testCaseCoverage.textContent = data.test_case_coverage || '';
  testCasesSection.classList.toggle('hidden', !data.test_case_coverage);

  const wasStreaming = resultCard.classList.contains('card--streaming');
  resultCard.classList.remove('hidden', 'card--streaming');
  resultFeedbackHeading.textContent = 'Avaliação';
  if (!wasStreaming) resultCard.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// ── Render history ────────────────────────────────────────────────────────────
function renderHistory(evaluations, total) {
  historyList.innerHTML = '';

  if (!evaluations.length) {
    const li = document.createElement('li');
    li.className = 'history-list__empty';
    li.textContent = 'Nenhuma avaliação ainda.';
    historyList.appendChild(li);
    historyTotal.classList.add('hidden');
    return;
  }

  evaluations.forEach(ev => {
    const cls = scoreClass(ev.score);
    const li = document.createElement('li');
    li.className = 'history-item';
    li.innerHTML = `
      <div class="history-item__badge history-item__badge--${cls}">${ev.score.toFixed(1)}</div>
      <div class="history-item__info">
        <div class="history-item__title" title="${ev.ticket_title || ''}">
          #${ev.ticket_id} — ${ev.ticket_title || '(sem título)'}
        </div>
        <div class="history-item__meta">${formatDate(ev.evaluated_at)}</div>
      </div>
    `;
    li.addEventListener('click', () => renderResult(ev));
    historyList.appendChild(li);
  });

  if (total > evaluations.length) {
    historyTotal.textContent = `Exibindo ${evaluations.length} de ${total} avaliações.`;
    historyTotal.classList.remove('hidden');
  } else {
    historyTotal.classList.add('hidden');
  }
}

// ── Load history ──────────────────────────────────────────────────────────────
async function loadHistory() {
  historyLoading.classList.remove('hidden');
  try {
    const res = await fetch(`${API_BASE}/evaluations?limit=20&offset=0`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    renderHistory(data.evaluations, data.total);
  } catch (err) {
    console.error('Error loading history:', err);
    historyList.innerHTML = '<li class="history-list__empty">Erro ao carregar histórico.</li>';
  } finally {
    historyLoading.classList.add('hidden');
  }
}

// ── Form submit ───────────────────────────────────────────────────────────────
async function* readEvaluationEvents(body) {
  const reader = body.pipeThrough(new TextDecoderStream()).getReader();
  let pending = '';
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      const lines = (pending + value).split('\n');
      pending = lines.pop();
      for (const line of lines) {
        if (line.trim()) yield JSON.parse(line);
      }
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}

cancelEvaluation.addEventListener('click', () => activeEvaluation?.abort());

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  if (activeEvaluation) return;
  clearError();

  const ticketId = ticketInput.value.trim();

  if (!ticketId) {
    showError('Por favor, informe o número do ticket.');
    return;
  }
  if (!/^\d+$/.test(ticketId)) {
    showError('O número do ticket deve conter apenas dígitos.');
    return;
  }

  const checkTestCases = consultarCasosDeTestesInput.checked;
  const checkDocuments = consultarDocumentosInput.checked;
  const checkExistingDefects = consultarDefeitosInput.checked;
  renderTestCases();
  renderRequirements();
  renderDefects();
  resultCard.classList.add('hidden');
  const controller = new AbortController();
  activeEvaluation = controller;
  evaluationStatus.textContent = 'Iniciando avaliação…';
  evaluationStatus.classList.remove('hidden');
  setLoading(true);
  try {
    const res = await fetch(`${API_BASE}/evaluate/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: controller.signal,
      body: JSON.stringify({
        ticket_id: ticketId,
        check_documents: checkDocuments,
        check_test_cases: checkTestCases,
        check_existing_defects: checkExistingDefects,
      }),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      const detail = err.detail || `Erro ${res.status}`;
      if (res.status === 404) {
        showError(`Ticket #${ticketId} não encontrado no Azure DevOps.`);
      } else {
        showError(detail);
      }
      return;
    }

    if (res.body) {
      for await (const event of readEvaluationEvents(res.body)) {
        if (event.type === 'status') {
          evaluationStatus.textContent = event.data;
        } else if (event.type === 'preview') {
          resultFeedback.textContent = event.data;
          if (resultCard.classList.contains('hidden')) {
            resultFeedbackHeading.textContent = 'Avaliação em andamento';
            resultCard.classList.add('card--streaming');
            resultCard.classList.remove('hidden');
            resultFeedbackHeading.scrollIntoView({ block: 'nearest' });
          }
        } else if (event.type === 'error') {
          showError(event.data);
          return;
        } else if (event.type === 'result') {
          renderResult(event.data, {
            checkTestCases,
            checkDocuments,
            checkExistingDefects,
          });
          void loadHistory();
          return;
        }
      }
    }
    showError('A conexão foi encerrada antes de receber a avaliação.');
  } catch (err) {
    if (!controller.signal.aborted) {
      showError('A comunicação com o servidor falhou. Tente novamente.');
      console.error(err);
    }
  } finally {
    activeEvaluation = null;
    evaluationStatus.classList.toggle('hidden', !controller.signal.aborted);
    evaluationStatus.textContent = controller.signal.aborted ? 'Avaliação cancelada.' : '';
    if (resultCard.classList.contains('card--streaming')) {
      resultCard.classList.add('hidden');
      resultCard.classList.remove('card--streaming');
      resultFeedback.textContent = '';
    }
    setLoading(false);
  }
});

// ── Refresh history button ────────────────────────────────────────────────────
refreshBtn.addEventListener('click', loadHistory);

// ── Initial load ──────────────────────────────────────────────────────────────
loadHistory();
