import { chromium } from 'playwright-core';
import { readFile } from 'node:fs/promises';
import assert from 'node:assert/strict';
const browser = await chromium.launch({ channel: 'chrome', headless: true });
try {
  const page = await browser.newPage({
    locale: 'pt-BR',
    viewport: { width: 1366, height: 840 },
  });
  page.setDefaultTimeout(4000);
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  const defect = {
    defect_id: 125,
    project: 'RUMO',
    title: 'Sinalização da rota',
    priority: 'High',
    state: 'Active',
    url: 'https://example.com',
    content: 'Relato do defeito',
  };
  const versions = [8.5, 6.5, 9, 5, 8].map((score, n) => ({
    id: n + 1,
    quality_audit:
      n === 0
        ? {
            prompt_version: 'quality-v1-test',
            summary: 'Resumo da falha',
            findings: {
              problem: 'Perda de sinal',
              evidence: { status: 'partial', evidence: 'Log incompleto' },
            },
            points: {
              clarity: 3,
              acceptance: 1,
              operation: 2,
              technical: 2,
              evidence: 0.5,
            },
            limits: ['Critérios fora do campo de aceite valem até 1 ponto.'],
          }
        : null,
    requested_checks: ['test_cases', 'existing_defects', 'requirements'],
    requirement_coverage: {
      status: 'partially_covered',
      summary: 'Cobertura limitada ao início.',
      requirements: [{ requirement_id: 45, evidence: 'Bloquear o início', justification: 'Só na partida.' }],
      candidates: [{ requirement_id: 45, title: 'Partida', project: 'RUMO',
        requirement_type: 'Requirement', state: 'New', revision: 3, hierarchy: 'Produto > Operação',
        content: 'Bloquear o início', url: 'https://example.com/45' }],
      gaps: [{ description: 'Perda durante a operação', recommendation: 'Especificar a interrupção.' }],
    },
    ticket_id: '1203',
    ticket_type: 'Bug',
    ticket_title: [
      'Mapa não exibe a posição atual do trem',
      'Falha de comunicação no painel de controle',
      'Revisar indicação de parada',
      'Falha ao iniciar o painel',
      'Atualização da rota',
    ][n],
    evaluated_at: '2026-12-10T10:00:00Z',
    analysis_language: n === 0 ? 'pt-BR' : null,
    analysis_metadata: n === 0 ? { analysis_language: 'pt-BR' } : null,
    artifacts: n === 0 ? {
      quality: { language: 'pt-BR', version: 'quality-pt' },
      requirements: { language: 'en-US', version: 'coverage-en' },
      test_cases: { language: 'pt-BR', version: 'tests-pt' },
      existing_defects: { language: 'en-US', version: 'defects-en' },
    } : undefined,
    score,
    verdict:
      'Revisar os requisitos e incluir evidências de reprodução. '.repeat(5),
    feedback: 'Teste de avaliação',
    strengths: ['Descrição'],
    additional_questions: ['Versão?'],
    consulted_requirements: [],
    consulted_defects: [defect],
    consulted_test_cases: [
      {
        case_id: 41,
        title: 'Abrir painel',
        products: ['CBL'],
        content: 'Painel visível',
        url: '',
      },
      {
        case_id: 42,
        title: 'Verificar mapa',
        products: ['TWC'],
        content: 'Exibir posição do trem',
        url: '',
      },
    ],
    test_case_coverage: 'Conclusão anterior',
    test_case_analysis: n
      ? null
      : {
          overall_coverage: 'Parcial',
          conclusion: 'Sem validação da falha.',
          analysis: [
            {
              test_case_id: 42,
              similarity: 'Alta',
              coverage: 'Parcial',
              justification: 'Mesmo mapa',
              covered_scenarios: ['Posição inicial'],
              coverage_gaps: ['Falha de rede'],
            },
            {
              test_case_id: 41,
              similarity: 'Baixa',
              coverage: 'Não identificada',
              justification: 'Outro painel',
              covered_scenarios: [],
              coverage_gaps: ['Posição'],
            },
          ],
        },
    existing_defect_analysis: JSON.stringify({
      analysis: [
        {
          defect_id: 125,
          similarity: 'Alta',
          justification: 'Falhas similares',
          differences: 'Ambientes diferentes',
        },
      ],
      conclusion: 'Revisar',
    }),
  }));
  let slow = false;
  let attempts = 0;
  let outdated = true;
  let requirementCalls = 0;
  const work = [];
  const batches = [];
  const policy = {sources:['requirements'],interval_hours:0,stale_hours:168,plan_id:null,suites:{},discover_after_sync:false,schedule_mode:'incremental'};
  const glossary = { project:'RUMO', entries: [] };
  await page.route('http://localhost:4555/**', async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.startsWith('/triage/')) {
      if (path.endsWith('/export/csv')) return route.fulfill({body:'Section;Score'});
      if(path==='/triage/batches/options') return route.fulfill({json:{
        types:{Bug:['Active'],Task:['Pending']},areas:['Project'],iterations:['Project'],severities:['Critical']
      }});
      if(path==='/triage/batches/plan')return route.fulfill({json:[{ticket_id:'72',status:'pending',execute:true,reuse:[],reasons:{quality:'Sem avaliação'}}]});
      if(path==='/triage/reports/production/8'){
        assert.equal(route.request().postDataJSON().confirmed,true);
        return route.fulfill({status:204});
      }
      if(path==='/triage/reports'){
        const row={ticket:'72',audit:8,classification:'incorrect',field:'Não',quote:'Existe em produção',reason:'Relato explícito'};
        const tables=route.request().postDataJSON().dataset==='production'?
          {summary:[{declared:0,potential:1}],tickets:[row],escapes:[{mode:'Consolidado',period:'2026-12',declared:1},{mode:'CBL',period:'2026-12',declared:1}],inconsistencies:[row]}:
          {summary:[{score:8}],tickets:[{ticket:'72'}],coverage:[{indicator:'requirements',rate:100}]};
        return route.fulfill({json:{tables,choices:{},project:'Example',url:'https://example.org/'}});
      }
      if(path==='/triage/batches/preview') return route.fulfill({json:[{id:72,title:'Teste em lote',state:'Active',type:'Bug'}]});
      if(path==='/triage/batches'){
        if(route.request().method()==='POST'){
          batches.push({id:1,analysis_language:route.request().headers()['accept-language'],created_at:new Date().toISOString(),payload:route.request().postDataJSON(),status:'queued',results:{},progress:0,stage:''});
          return route.fulfill({json:batches[0]});
        }
        return route.fulfill({json:batches});
      }
      if(path==='/triage/batches/1/pause'){
        batches[0].status='paused';
        return route.fulfill({json:batches[0]});
      }
      if (path === '/triage/knowledge') return route.fulfill({json:{
        project:'RUMO',policy,next_run:null,sources:[{source:'requirements',count:13,status:'stale',detail:'15 trechos',products:{CBL:13}}]
      }});
      if (path === '/triage/knowledge/settings') {
        Object.assign(policy,route.request().postDataJSON());
        return route.fulfill({json:policy});
      }
      if (path === '/triage/knowledge/jobs') {
        if (route.request().method()==='POST') {
          const data=route.request().postDataJSON();
          assert.equal(data.source,'requirements');
          work.push({...data,id:1,status:'queued',progress:0,stage:'Aguardando',results:{}});
          return route.fulfill({json:work[0]});
        }
        return route.fulfill({json:work});
      }
      if(path==='/triage/knowledge/jobs/1'){
        work[0].status='cancelled';
        return route.fulfill({status:204});
      }
      if (path === '/triage/glossary') {
        if (route.request().method() === 'POST') {
          const [term] = route.request().postDataJSON();
          glossary.entries.push({...term,id:1,revision:1,status:'proposed',published:null,evidence:[],counts:{}});
          return route.fulfill({json: glossary.entries});
        }
        return route.fulfill({json:glossary});
      }
      if (path === '/triage/glossary/1') {
        const data = route.request().postDataJSON();
        assert.equal(data.action,'approve');
        Object.assign(glossary.entries[0],{published:data.draft,status:'approved',revision:2});
        return route.fulfill({json:glossary.entries[0]});
      }
      if (path === '/triage/healthz') {
        return route.fulfill({
          json: outdated
            ? { status: 'ok' }
            : { status: 'ok', quality_version: 'quality-v2-test' },
        });
      }
      if (path.endsWith('/scenarios')) {
        if (route.request().method() === 'GET') {
          return route.fulfill({json: {report: null, reviews: {}}});
        }
        return route.fulfill({json: {
          project: 'RUMO', prompt_version: 'v1', model: 'local', links: null,
          artifact: { language: 'pt-BR', version: 'scenarios-pt' },
          results: [{
            scenario: {behavior: 'Bloquear comando', source: 'Falha de comunicação'},
            requirements: versions[0].requirement_coverage,
            cases: [], tests: {analysis: [], conclusion: 'Sem evidência.'},
            test_status: 'inconclusive', diagnosis: 'Revisar dados.', pairs: [],
          }],
        }});
      }
      if (path.endsWith('/scenario-benchmark')) return route.fulfill({json: []});
      if (path.endsWith('/scenarios/0/review')) {
        assert.equal(route.request().method(), 'PUT');
        const review = route.request().postDataJSON();
        assert.deepEqual(review.requirement_ids, [45, 46]);
        return route.fulfill({json: review});
      }
      if (path.endsWith('/requirement-proposals')) {
        assert.equal(route.request().method(), 'POST');
        requirementCalls++;
        versions[0].has_requirements = true;
        versions[0].requirement_proposals = {
          artifact: { language: 'en-US', version: 'proposals-en' },
          ticket_id: '1203',
          clarification_questions: [],
          requirements: [
            {
              identifier: 'REQ-1-01',
              title: 'Atualizar mapa',
              statement: 'Ao reconectar, o mapa deve exibir a posição atual.',
              category: 'Funcional',
              safety: 'A confirmar',
              safety_rationale: 'Falta análise de risco',
              rationale: 'Recuperação da posição',
              ticket_source: 'description',
              source_ids: [],
              modes: [],
              business_rules: ['Usar a posição confirmada'],
              verification_methods: ['Teste'],
              verification_strategy: 'Simular reconexão',
              acceptance_criteria: ['Posição correta após reconexão'],
            },
          ],
        };
        return route.fulfill({ json: versions[0].requirement_proposals });
      }
      if (path.endsWith('/test-case-proposals')) {
        assert.equal(path, '/triage/tickets/evaluations/1/test-case-proposals');
        assert.equal(route.request().method(), 'POST');
        if (++attempts === 1) return route.fulfill({ status: 502 });
        versions[0].has_proposals = true;
        versions[0].case_proposals = {
          artifact: { language: 'pt-BR', version: 'cases-pt' },
          ticket_id: '1203',
          unreviewed_cases: [1],
          proposals: {
            rationale: 'Lacuna na recuperação',
            clarification_questions: ['Qual o tempo limite?'],
            cases: [
              {
                title: 'Recuperar posição',
                objective: 'Validar reconexão',
                preconditions: ['Mapa ativo'],
                steps: [
                  {
                    test_step: 1,
                    step_action: 'Restaurar conexão',
                    step_expected: 'Posição atualizada',
                  },
                ],
              },
            ],
          },
        };
        return route.fulfill({ json: versions[0].case_proposals });
      }
      if (path.endsWith('/suggestions'))
        return route.fulfill({
          json: [{ ticket_id: '88', ticket_title: 'Comunicação interrompida' }],
        });
      if (path.endsWith('/stream')) {
        if (slow) await new Promise((r) => setTimeout(r, 1200));
        return route.fulfill({
          body: JSON.stringify({ type: 'result', data: versions[0] }) + '\n',
        });
      }
      return route.fulfill({
        json: path.endsWith('/overview')
          ? {
              project: 'RUMO',
              model_name: 'qwen3.5:4b',
              items: versions,
              ticket_base: 'https://example.com/',
            }
          : versions,
      });
    }
    if (
      ['/static/css/wabtec-white.svg', '/static/css/wabtec.ico'].includes(path)
    )
      return route.fulfill({ path: path.slice('/static/'.length) });
    if (path.startsWith('/assets/') && path.endsWith('.woff2'))
      return route.fulfill({ path: 'dist' + path, contentType: 'font/woff2' });
    if (path === '/' || path.startsWith('/assets/'))
      return route.fulfill({
        body: await readFile('dist' + (path === '/' ? '/index.html' : path)),
        contentType:
          path === '/'
            ? 'text/html'
            : path.endsWith('.css')
              ? 'text/css'
              : 'text/javascript',
      });
    return route.abort();
  });
  await page.goto('http://localhost:4555/');
  await page.locator('a.record').first().waitFor();
  await page.locator('a.record').first().getByText('Casos de teste').waitFor();
  await page.locator('.status').getByText('qwen3.5:4b').waitFor();
  await page
    .getByRole('link', { name: 'Documentos de modos de operação' })
    .waitFor();
  const fonts = await page.evaluate(async () => {
    await document.fonts.ready;
    return ['h1', '.ticket-id'].map((selector) => {
      const style = getComputedStyle(document.querySelector(selector));
      const family = style.fontFamily.split(',')[0].replace(/["']/g, '');
      return Array.from(document.fonts).some(
        (font) => font.family === family && font.status === 'loaded',
      )
        ? family
        : null;
    });
  });
  assert.deepEqual(fonts, ['Roboto', 'Roboto Mono']);
  const checkBrand = async (selector) => {
    const logo = page.locator(selector);
    await logo.waitFor();
    await logo.evaluate((img) => img.decode());
  };
  await checkBrand('.wordmark');
  const toggle = page.locator('header .desktop');
  await toggle.click();
  await checkBrand('.brandIcon');
  await toggle.click();
  if (process.env.UI_SCREENSHOT)
    await page.screenshot({ path: process.env.UI_SCREENSHOT });
  async function checkPalette() {
    await page.locator('a.record').first().hover();
    const colors = await page.evaluate(() => {
      const style = (selector) =>
        getComputedStyle(document.querySelector(selector));
      return [
        [style('.primary').color, style('.primary').backgroundColor],
        [style('aside .active').color, style('aside .active').backgroundColor],
        [style('.muted').color, style('.shell').backgroundColor],
        [style('.ticket b').color, style('.panel').backgroundColor],
        [style('.ticket b').color, style('a.record').backgroundColor],
      ];
    });
    const luminance = (color) => {
      const channels = color.match(/\d+/g).map((value) => {
        const x = Number(value) / 255;
        return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4;
      });
      return channels[0] * 0.2126 + channels[1] * 0.7152 + channels[2] * 0.0722;
    };
    assert.equal(colors[0][1], 'rgb(215, 0, 16)');
    for (const [text, background] of colors) {
      const [a, b] = [text, background].map(luminance);
      assert((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05) >= 4.5);
    }
  }
  await checkPalette();
  await page.getByLabel('Alternar tema').click();
  await checkPalette();
  await page.getByLabel('Alternar tema').click();
  const ticket = page.locator('#ticket');
  await ticket.fill('comunicacao');
  await page.getByRole('option', { name: /Comunicação/ }).waitFor();
  await ticket.press('ArrowDown');
  await ticket.press('Enter');
  assert.equal(await ticket.inputValue(), '88');
  await ticket.fill('Mapa');
  await page.getByRole('option', { name: /Mapa/ }).click();
  assert.equal(await ticket.inputValue(), '1203');
  await ticket.fill('999999');
  await ticket.press('Escape');
  assert.equal(await ticket.inputValue(), '999999');
  await ticket.fill('1203');
  const language = page.locator('#language');
  await language.selectOption('en-US');
  await page.getByRole('link',{name:'Reports',exact:true}).waitFor();
  assert.equal(await ticket.inputValue(),'1203');
  assert.equal(await page.locator('html').getAttribute('lang'),'en-US');
  await language.selectOption('pt-BR');
  const choices = page.locator('.choices');
  const checkButtonLayout = async () => {
    const automation = page.getByRole('button', {
      name: 'Criar testes automatizados Em breve',
    });
    assert(await automation.isVisible());
    assert(await automation.isDisabled());
    const button = await page.locator('.primary').boundingBox();
    const search = await page.locator('.ticket-search .search').boundingBox();
    assert.equal(button.height, search.height);
    const icons = page.locator('.primary svg');
    for (const icon of await icons.all()) {
      const box = await icon.boundingBox();
      assert(
        Math.abs(box.y + box.height / 2 - button.y - button.height / 2) < 1,
      );
    }
  };
  await checkButtonLayout();
  await choices.getByText('Cobertura de requisitos', { exact: true }).click();
  await choices.getByText('Cobertura adicional', { exact: true }).click();
  await choices.getByText('Revisão de requisitos', { exact: true }).click();
  await choices.getByText('Defeitos similares', { exact: true }).click();
  await page.locator('.primary').click();
  await page.getByText(/Versão da API incompatível/).waitFor();
  outdated = false;
  const stream = page.waitForRequest('**/evaluate/stream');
  await page.locator('.primary').click();
  const body = (await stream).postDataJSON();
  assert(body.check_test_cases && !body.check_additional_coverage);
  assert(body.check_requirements);
  assert(!body.check_requirement_review);
  await page.getByText(/A avaliação foi salva/).waitFor();
  await page.getByRole('button', { name: 'Tentar novamente' }).click();
  await page.getByText(/Posição atualizada/).waitFor();
  await page.getByText(/Revisão indisponível/).waitFor();
  const checkScore = async () => {
    const score = page.locator('.verdict .score');
    assert.equal(await score.innerText(), '8,5');
    assert(
      await score.evaluate((element) => {
        const range = document.createRange();
        range.selectNodeContents(element);
        return (
          range.getClientRects().length === 1 &&
          element.scrollWidth <= element.clientWidth
        );
      }),
    );
  };
  await checkScore();
  await page.getByText(/Idioma do veredito · Português · Versão da geração quality-pt/).waitFor();
  const checkArtifact = (language, version) =>
    page.getByText(`Idioma solicitado · ${language} · Versão da geração ${version}`, {exact: true}).waitFor();
  const desktop = page.viewportSize();
  await page.setViewportSize({ width: 375, height: 760 });
  await checkScore();
  await page.getByRole('tab', { name: 'Visão geral' }).click();
  await checkArtifact('Inglês', 'coverage-en');
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  const scenarioTab = page.getByRole('tab', { name: 'Cenários e rastreabilidade' });
  await scenarioTab.focus();
  await scenarioTab.press('Enter');
  await page.getByRole('button', {name: 'Analisar cenários'}).click();
  await page.getByText(/Consulta de vínculos indisponível/).waitFor();
  await checkArtifact('Português', 'scenarios-pt');
  await page.getByText('Revisar classificação').click();
  await page.getByLabel('Cobertura esperada de requisitos').selectOption('covered');
  await page.getByLabel('Cobertura esperada de testes').selectOption('inconclusive');
  await page.getByLabel('IDs de requisitos', {exact:true}).fill('45, 46');
  await page.getByRole('button', {name: 'Salvar revisão'}).click();
  await page.getByText('Revisão registrada.').waitFor();
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  const coverageTab = page.getByRole('tab', { name: 'Cobertura de requisitos' });
  await coverageTab.focus();
  await coverageTab.press('Enter');
  await page.getByText('Perda durante a operação').waitFor();
  await checkArtifact('Inglês', 'coverage-en');
  await page.getByRole('link', { name: /#45/ }).waitFor();
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.getByRole('tab', { name: 'Cobertura adicional' }).click();
  await page.setViewportSize(desktop);
  assert.equal(
    await page.getByText(/Revisão do caso|Melhorias sugeridas/).count(),
    0,
  );
  await page.getByText(/Qual o tempo limite/).waitFor();
  await checkArtifact('Português', 'cases-pt');
  await page.getByRole('tab', { name: 'Revisão de requisitos' }).click();
  await page.getByText(/Usar a posição confirmada/).waitFor();
  await checkArtifact('Inglês', 'proposals-en');
  await page.getByText(/Posição correta após reconexão/).waitFor();
  await page.getByRole('tab', { name: /Testes/ }).click();
  await page.getByText('Cobertura geral').waitFor();
  await checkArtifact('Português', 'tests-pt');
  const firstCase = page.locator('article.evidence').first();
  await firstCase.getByText('Verificar mapa').waitFor();
  await firstCase.getByText('Falha de rede').waitFor();
  await firstCase.getByText('Caso de teste original').click();
  await firstCase.getByText('Exibir posição do trem').waitFor();
  await page.getByRole('tab', { name: /Defeitos/ }).click();
  await page.getByText('Falhas similares').waitFor();
  await checkArtifact('Inglês', 'defects-en');
  await page.getByText('Ticket original', { exact: true }).last().click();
  await page.getByText('Relato do defeito').waitFor();
  await page.getByRole('link', { name: 'Histórico', exact: true }).click();
  await page.locator('input[type=search]').fill('Mapa');
  assert.equal(await page.locator('a.record').count(), 1);
  await page.locator('a.record').getByText('Cobertura adicional').waitFor();
  await page.locator('a.record').click();
  await page.reload();
  await page.getByText(/Posição atualizada/).waitFor();
  await page.getByRole('tab', { name: 'Revisão de requisitos' }).click();
  await page.getByText(/Simular reconexão/).waitFor();
  assert.equal(requirementCalls, 1);
  await page.getByText('Composição da nota').click();
  await page.getByText(/Perda de sinal/).waitFor();
  await page.getByText(/Parcial · Log incompleto/).waitFor();
  await page.getByText(/Critérios fora do campo/).waitFor();
  await language.selectOption('en-US');
  await page.locator('.result').getByText(/Verdict language · Portuguese/).waitFor();
  await page.getByText('Criteria outside the acceptance field earn at most 1 point.').waitFor();
  await page.getByText('Requested language · English · Generation version proposals-en').waitFor();
  assert.equal(requirementCalls, 1);
  await page.locator('.verdict').getByText(/Revisar os requisitos/).waitFor();
  await language.selectOption('pt-BR');
  assert.equal(attempts, 2);
  await page.locator('select:not(#language)').selectOption('2');
  await page.locator('.comparison').waitFor();
  await page
    .getByRole('tab', { name: /Testes/ })
    .last()
    .click();
  await page.getByText('Conclusão anterior').waitFor();
  await page.getByText('Idioma e versão da geração não registrados', {exact: true}).waitFor();
  await page.getByRole('link', { name: 'Visão geral' }).click();
  await page.locator('.metrics').waitFor();
  await page.getByRole('link', { name: 'Avaliar ticket' }).click();
  assert.equal(attempts, 2);
  assert(
    await page
      .getByRole('checkbox', { name: /Revisão de requisitos/ })
      .isEnabled(),
  );
  slow = true;
  await page.locator('#ticket').fill('1203');
  await page.getByRole('button',{name:'Verificar validade'}).click();
  await page.getByText('Qualidade · Sem avaliação').waitFor();
  await page.locator('.primary').click();
  await page.getByText('Cancelar').click();
  await page.getByText('Avaliação cancelada.').waitFor();
  await page.getByLabel('Alternar tema').click();
  await page.setViewportSize({ width: 375, height: 760 });
  await checkButtonLayout();
  assert(
    await page.evaluate(() => document.documentElement.scrollWidth <= 375),
  );
  await page.getByLabel('Abrir menu').click();
  await checkBrand('.wordmark');
  await page.getByRole('link', { name: 'Configurações' }).click();
  await page.getByText('Consultas padrão').waitFor();
  await page.getByLabel('Abrir menu').click();
  await page.getByRole('link', { name: 'Glossário' }).click();
  await page.getByRole('button', { name: 'Novo termo' }).click();
  await page.getByLabel('Termo ou sigla').fill('XYZ');
  await page.getByLabel('Definição', {exact:true}).fill('Definição de teste');
  await page.getByRole('button', { name: 'Salvar proposta' }).click();
  await page.getByRole('button', { name: 'Revisar XYZ' }).click();
  await page.getByRole('button', { name: 'Aprovar', exact:true }).press('Enter');
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.getByRole('button', { name: 'Confirmar publicação' }).click();
  await page.getByText('Aprovado',{exact:true}).first().waitFor({state:'attached'});
  await page.getByText('Publicados · 1').waitFor();
  await page.getByLabel('Abrir menu').click();
  await page.getByRole('link',{name:'Base de conhecimento'}).click();
  await page.getByText('Desatualizada',{exact:true}).waitFor();
  await page.getByRole('button',{name:'Sincronizar Requisitos'}).press('Enter');
  await page.getByRole('button',{name:'Cancelar tarefa'}).click();
  await page.getByText(/Cancelada/).waitFor();
  await page.getByText('Fontes e agendamento').click();
  await page.getByLabel(/Intervalo em horas/).fill('12');
  await page.getByRole('button',{name:'Salvar configuração'}).click();
  await page.getByText('Configuração salva.').waitFor();
  assert.equal(policy.interval_hours,12);
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.getByLabel('Abrir menu').click();
  await page.getByRole('link',{name:'Análise em lote'}).click();
  await page.getByText('Tipos · Bug',{exact:true}).press('Enter');
  await page.getByRole('checkbox',{name:'Task',exact:true}).check();
  await page.getByText('Estados · Sem filtro',{exact:true}).click();
  await page.getByRole('checkbox',{name:'Pending'}).check();
  await page.getByLabel('IDs específicos').fill('0');
  await page.getByRole('button',{name:'Buscar tickets'}).press('Enter');
  await page.getByText(/IDs numéricos positivos/).waitFor();
  await page.getByLabel('IDs específicos').fill('72, 72\n72');
  const previewRequest=page.waitForRequest(r=>r.url().endsWith('/batches/preview'));
  await page.getByRole('button',{name:'Buscar tickets'}).press('Enter');
  assert.deepEqual((await previewRequest).postDataJSON(),{ids:[72],types:'Bug,Task',states:'Pending'});
  await page.getByText(/Teste em lote/).waitFor();
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.getByText('1 para avaliar · 0 sem nova análise').waitFor();
  await page.getByText('Motivos por ticket').click();
  await page.getByText('Qualidade · Sem avaliação').waitFor();
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.getByRole('button',{name:'Iniciar lote'}).click();
  await page.getByRole('button',{name:'Pausar'}).click();
  await page.getByText('Pausado',{exact:true}).waitFor();
  assert.equal(batches[0].payload.mode,'incremental');
  assert.deepEqual(batches[0].payload.ids,[72]);
  await page.getByText('Idioma do lote · Português', {exact:true}).waitFor();
  await page.getByText('Ver relatório do lote #1').click();
  await page.getByRole('heading',{name:'Cobertura',exact:true}).waitFor();
  await page.getByRole('button',{name:'Escapes para produção'}).press('Enter');
  await page.getByRole('cell',{name:'CBL'}).waitFor();
  await page.getByRole('button',{name:'Revisão cadastral'}).click();
  await page.getByText('Revisar #72').click();
  await page.getByRole('button',{name:'Confirmar escape'}).click();
  await page.getByText('Revisão salva.').waitFor();
  await language.selectOption('en-US');
  await page.getByRole('heading',{name:'Reports',exact:true}).waitFor();
  const fileRequest = page.waitForRequest('**/export/csv');
  await page.getByRole('button',{name:'Export CSV'}).click();
  assert.equal((await fileRequest).headers()['accept-language'],'en-US');
  await page.reload();
  await page.getByRole('heading',{name:'Reports',exact:true}).waitFor();
  assert.equal(await language.inputValue(),'en-US');
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  assert.deepEqual(errors, []);
  console.log('Browser checks passed');
} finally {
  await browser.close();
}
