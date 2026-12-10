(() => {
  const api = '/api/post-training-collection';
  const base = '/data/post-training-collection';
  const query = new URLSearchParams(location.search);
  const project = query.get('project');
  const edge = '/data/edge-collection' + (project ? '?project=' + encodeURIComponent(project) : '');
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c =>
    ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[c]);
  const hrefTask = id => base + '/' + encodeURIComponent(id) + '#instructions';
  function hrefEdge(id, packageId) {
    const params = new URLSearchParams({task:id});
    if (packageId) params.set('package', packageId);
    if (project) params.set('project',project);
    return esc('/data/edge-collection?' + params);
  }
  const taskApi = id => '/tasks/' + encodeURIComponent(id) + '/agent';
  const list = values => values?.length ? values.map(esc).join('、') : '—';
  const button = (label, action) => `<button type="button" class="agent-button" data-agent-action="${action}">${label}</button>`;
  const taskLink = id => `<a href="${hrefTask(id)}">${esc(id)}</a>`;
  async function request(path, options = {}) {
    const response = await fetch(api + path, options);
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw Error(data.error || (response.status === 403 ? '当前角色无权访问' : '请求失败，请重试'));
    return data;
  }
  const post = (path, data) => request(path, {
    method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(data)
  });
  const statusText = ({status, stage, error}) => ({
    generating: stage === 'queued' ? '等待生成' : '生成中', failed: '生成失败 · ' + (error || '未知原因'), unpublished: '任务发布后开始生成', ready: '生成完成'
  })[status] || '';
  const instructions = [
    ['id','指令 ID'], ['name','指令名称'], ['type','指令类型'], ['workspace','工作区'], ['scene','场景'],
    ['description','指令描述'], ['iteration','指令迭代'],
    ['difficulty','难度'], ['props','道具'], ['references','参考图'],
    ['progress','采集进度'], ['status','状态']
  ];
  const packages = [['id','指令包 ID'], ['name','指令包名称'], ['props','道具'], ['progress','采集进度'], ['status','状态']];
  const input = (key, label) => `<label>${label}<input type="search" name="${key}" placeholder="${label}"></label>`;
  function refs(values) {
    return values?.length ? `<div class="agent-references">${values.map((url, i) =>
      `<button type="button" class="agent-reference" data-photo="${esc(url)}" aria-label="查看参考图 ${i+1}"><img src="${esc(url)}" alt="参考图 ${i+1}" loading="lazy"></button>`).join('')}</div>` : '—';
  }
  function referenceThumbnails(values) {
    if (!values?.length) return '—';
    const label = `查看全部参考图（${values.length} 张）`;
    return `<div class="agent-references agent-reference-thumbnails" data-reference-gallery="${esc(JSON.stringify(values))}">
      ${values.slice(0, 3).map((url, index) => `<button type="button" class="agent-reference" data-open-reference-gallery
        aria-label="${label}，缩略图 ${index + 1}"><img src="${esc(url)}" alt="" loading="lazy"></button>`).join('')}
      ${values.length > 3 ? `<button type="button" class="agent-button agent-reference-more" data-open-reference-gallery aria-label="${label}">+${values.length - 3}</button>` : ''}
    </div>`;
  }
  const instructionList = '/data/instruction-management?agent=1';
  const jobOutputButton = ({id,count}, kind) => count > 0
      ? `<button type="button" class="agent-job-output" data-job-output="${kind}" data-output-job-id="${esc(id)}"
          aria-label="查看生成的${kind === 'instructions' ? '指令' : '指令包'}（${count}）">${count}</button>`
      : esc(count ?? 0);
  const cells = {
    details: ({task, id}) => `<a href="${instructionList}&amp;task=${encodeURIComponent(task)}&amp;instruction=${encodeURIComponent(id)}">详情</a>`,
    type: () => 'Agent 指令',
    taskId: taskLink,
    id: value => `<span class="s026-code agent-number">${esc(value)}</span>`,
    props: list,
    references: referenceThumbnails,
    description: value => value ? `<span class="agent-description" tabindex="0" title="${esc(value)}">${esc(value)}</span>` : '—',
    tags: list,
    user: job => job.uploaded_at && job.uploaded_by
      ? `<span class="agent-upload-user" tabindex="0" data-created-time="${esc(formatUploadTime(job.uploaded_at))}" aria-label="${esc(job.uploaded_by)}，创建时间 ${esc(formatUploadTime(job.uploaded_at))}">${esc(job.uploaded_by)}</span>`
      : esc(job.uploaded_by || '—'),
    jobState: state => {
      const label = state === 'waiting' ? '排队中' : jobStates[state] || '已完成';
      const hint = jobStateHints[state];
      return hint ? `<span class="agent-job-state">${label} <span class="agent-state-help" tabindex="0"
        aria-label="${hint}">?</span><span class="agent-state-tooltip" aria-hidden="true">${hint}</span></span>` : label;
    },
    jobResult: result => `<span class="agent-photo-state" data-state="${result.status === 'ready' ? 'completed' : esc(result.status)}"
      ${result.error ? `tabindex="0" data-failure-reason="${esc(result.error)}" aria-label="${esc(result.text)}，${esc(result.error)}"` : ''}>${esc(result.text)}</span>`,
    instructionOutput: value => jobOutputButton(value, 'instructions'),
    packageOutput: value => jobOutputButton(value, 'packages'),
    jobActions: job => `<div class="agent-job-actions">
      ${job.can_view ? `<button type="button" class="agent-button" data-job-view="${esc(job.id)}">查看</button>` : ''}
      ${job.can_retry ? `<button type="button" class="agent-button" data-job-retry="${esc(job.id)}">重试</button>` : ''}
    </div>`
  };
  function table(fields, rows) {
    return `<div class="agent-table-wrap"><table class="agent-table"><thead><tr>${fields.map(([key, label]) =>
      `<th scope="col" data-column="${key}">${label}</th>`).join('')}</tr></thead><tbody>${rows.length ?
      rows.map(row => `<tr>${fields.map(([key]) =>
        `<td data-column="${key}">${cells[key] ? cells[key](row[key]) : esc(row[key] ?? '—')}</td>`).join('')}</tr>`).join('') :
      `<tr><td colspan="${fields.length}" class="agent-empty">暂无符合条件的数据</td></tr>`}</tbody></table></div>`;
  }
  const collectionStatuses = ['待领取','采集中','已完成'];
  const collectionStatus = status => ({未提交:'待领取',待采集:'待领取',未采满:'采集中',已采满:'已完成'})[status] || status;
  function filters(root, fields, rows, searchable, leadingControls = '') {
    const criteria = fields.filter(([key]) => searchable.includes(key));
    root.innerHTML = `<form class="agent-filters${leadingControls ? ' agent-view-filters' : ''}">${leadingControls}<div class="agent-filter-controls">${criteria.map(([key,label]) => {
      if (!['type','workspace','iteration','status'].includes(key) || key === 'iteration' && !searchable.includes('workspace')) {
        return leadingControls ? `<input type="search" name="${key}" aria-label="${label}" placeholder="${label}">` : input(key,label);
      }
      const values = leadingControls && key === 'status'
        ? collectionStatuses : [...new Set(rows.map(row => row[key]).filter(Boolean))];
      const select = `<select name="${key}" aria-label="${label}"><option value="">${leadingControls ? '全部' + label : '全部'}</option>${values.map(value =>
        `<option value="${esc(value)}">${esc(value)}</option>`).join('')}</select>`;
      return leadingControls ? select : `<label>${label}${select}</label>`;
    }).join('')}<button type="reset" class="agent-button">重置</button></div></form><div class="agent-results"></div>`;
    const form = root.querySelector('form');
    function update() {
      const match = rows.filter(row => criteria.every(([key]) => {
        const control = form.elements[key];
        const query = control.value.trim().toLowerCase();
        if (key === 'props') return !query || (row.props || []).some(prop => prop.toLowerCase().includes(query));
        const value = String(row[key] ?? '').toLowerCase();
        return !query || (control.tagName === 'SELECT' || key === 'progress' ? value === query : value.includes(query));
      }));
      root.querySelector('.agent-results').innerHTML = table(fields, match);
    }
    form.addEventListener('submit', event => event.preventDefault());
    form.addEventListener('input', update);
    form.addEventListener('reset', () => setTimeout(update, 0));
    update();
  }
  function openPhoto(url) {
    const dialog = document.createElement('dialog');
    dialog.className = 'agent-photo';
    dialog.innerHTML = '<form method="dialog"><button class="agent-button" autofocus>关闭</button></form><img alt="指令参考图">';
    dialog.querySelector('img').src = url;
    dialog.addEventListener('close', () => dialog.remove(), {once:true});
    document.body.append(dialog);
    dialog.showModal();
  }
  function openReferenceGallery(trigger) {
    const values = JSON.parse(trigger.closest('[data-reference-gallery]').dataset.referenceGallery);
    const dialog = document.createElement('dialog');
    dialog.className = 'agent-reference-gallery';
    dialog.setAttribute('aria-labelledby', 'agent-reference-gallery-title');
    dialog.innerHTML = `<header>
      <h2 id="agent-reference-gallery-title">参考图（${values.length} 张）</h2>
      <form method="dialog"><button class="agent-button" autofocus>关闭</button></form>
    </header>${refs(values)}`;
    dialog.addEventListener('close', () => dialog.remove(), {once:true});
    document.body.append(dialog);
    dialog.showModal();
  }
  document.addEventListener('click', event => {
    const galleryTrigger = event.target.closest('[data-open-reference-gallery]');
    if (galleryTrigger) {
      openReferenceGallery(galleryTrigger);
      return;
    }
    const photo = event.target.closest('[data-photo]');
    if (photo) openPhoto(photo.dataset.photo);
  });

  function poll(root, load, readStatus) {
    const timer = setInterval(() => {
      if (!root.isConnected || root.hidden || document.hidden) {
        if (!root.isConnected) clearInterval(timer);
        return;
      }
      if (readStatus() === 'generating') load();
    }, 2500);
    return () => clearInterval(timer);
  }
  const taskPanels = new WeakMap();
  const photoStates = {pending:'待处理',processing:'处理中',completed:'已完成',failed:'处理失败'};

  function formatUploadTime(value) {
    return new Intl.DateTimeFormat('zh-CN', {dateStyle:'medium',timeStyle:'medium',hour12:false}).format(new Date(value));
  }

  const jobStateHints = {
        waiting:'同一工作区的前序任务处理完成后，将继续安排本任务。',
        queued:'任务已就绪，正在等待可用的 Agent 资源。'
      };
  const jobStates = {waiting:'排队中',queued:'待处理',processing:'处理中',ready:'处理成功',failed:'处理失败'};
  function jobDisplayId(job, taskId, sequence) {
    return job.id.startsWith('DEMO-') ? job.id.replace(/\D/g,'') : `${taskId}1${String(sequence).padStart(6,'0')}`;
  }
  const jobFilterLabels = {workspace:'工作区', uploaded_by:'创建用户', state:'状态', result:'结果'};
  const jobStateLabels = {...jobStates, completed:'已完成'};
  const jobResultLabels = {'':'暂无结果', ready:jobStates.ready, failed:jobStates.failed};
  function jobTable(jobs, allowRetry) {
    return table([
      ['id','任务 ID'], ['workspace','工作区'], ['images','图片数'], ['instructionOutput','指令数'],
      ['packageOutput','指令包数'], ['user','创建用户'], ['jobState','状态'], ['jobResult','结果'], ['jobActions','操作']
    ], jobs.map(job => ({...job,
      id:job.displayId, user:job,
      instructionOutput:{id:job.id, count:job.instructions}, packageOutput:{id:job.id, count:job.packages},
      jobActions:{...job, can_retry:job.can_retry && allowRetry}, jobState:job.state,
      jobResult:{text:jobStates[job.result] || '—', status:job.result, error:job.error}})));
  }

  async function showJobOutput(taskId, jobId, displayId, kind) {
    const isInstructions = kind === 'instructions';
    const title = isInstructions ? '生成的指令' : '生成的指令包';
    const dialog = document.createElement('dialog');
    dialog.className = 'agent-reference-gallery agent-output-dialog';
    dialog.setAttribute('aria-labelledby', 'agent-output-title');
    dialog.innerHTML = `<header><div><h2 id="agent-output-title">${title}</h2><small>任务 ID ${esc(displayId)}</small></div>
      <form method="dialog"><button class="agent-button" autofocus>关闭</button></form></header>
      <div aria-live="polite">正在加载…</div>`;
    dialog.addEventListener('close', () => dialog.remove(), {once:true});
    document.body.append(dialog);
    dialog.showModal();
    const content = dialog.querySelector('[aria-live]');
    try {
      const results = await request(taskApi(taskId) + '/jobs/' + encodeURIComponent(jobId) + '/results');
      const fields = isInstructions
        ? [['id','指令 ID'], ['name','指令名称'], ['description','指令描述']]
        : [['id','指令包 ID'], ['name','指令包名称'], ['instruction_count','指令数量']];
      content.innerHTML = table(fields, displayRows(results[kind]));
    } catch (error) {
      content.textContent = error.message;
    }
  }

  function createJobDrawer(task, onSubmitted) {
    const id = task.id;
    const drawer = document.createElement('dialog');
    drawer.className = 'agent-progress-drawer agent-create-drawer';
    drawer.setAttribute('aria-labelledby','agent-progress-title');
    drawer.innerHTML = `<header><h2 id="agent-progress-title">生成指令</h2></header>
      <input type="file" accept="image/jpeg,image/png,image/webp" multiple hidden>
      <form id="agent-create-job-form" class="agent-upload-draft">
        ${task.generation_workspaces.length ? `<label class="agent-create-workspace"><span>工作区 <em aria-hidden="true">*</em></span><select name="workspace" required><option value="">选择工作区</option>
          ${task.generation_workspaces.map(w=>`<option value="${esc(w)}">${esc(w)}</option>`).join('')}</select></label>` : ''}
        <section class="agent-create-photos" aria-labelledby="agent-create-photos-title">
          <h3 id="agent-create-photos-title">工作区图片 <em aria-hidden="true">*</em>
            <small id="agent-create-photo-limit">至少1张，最多50张</small>
          </h3>
          <div class="agent-create-photo-grid">
            <div data-draft-photos></div>
            <button type="button" class="agent-upload-tile" data-agent-action="pick-photos" aria-describedby="agent-create-photo-limit">＋ 上传图片</button>
          </div>
        </section>
        <p role="status" data-upload-status></p>
      </form>
      <footer class="agent-create-footer">
        <button type="button" class="agent-button" data-cancel-job>取消</button>
        <button type="submit" class="agent-button primary" form="agent-create-job-form" disabled>确认</button>
      </footer>`;
    document.body.append(drawer);
    drawer.showModal();
    const picker = drawer.querySelector('input[type=file]');
    const form = drawer.querySelector('.agent-upload-draft');
    const status = form.querySelector('[data-upload-status]');
    const draft = [];
    const confirmJob = drawer.querySelector('button[form="agent-create-job-form"]');
    drawer.querySelector('[data-cancel-job]')?.addEventListener('click', () => drawer.close());
    function renderDraft() {
      if (confirmJob) confirmJob.disabled = !draft.length;
      form.querySelector('[data-draft-photos]').innerHTML = draft.map(({file,url},index) =>
        `<div>${refs([url])}<small>${esc(file.name)}</small>
        <button type="button" class="agent-button" data-remove-draft="${index}">删除</button></div>`).join('');
    }
    function clearDraft() {
      draft.splice(0).forEach(item => URL.revokeObjectURL(item.url));
      renderDraft();
    }
    drawer.querySelector('[data-agent-action=pick-photos]')?.addEventListener('click', () => picker.click());
    picker.onchange = () => {
      const files = Array.from(picker.files);
      picker.value = '';
      if (draft.length + files.length > 50) {
        form.hidden = false;
        status.textContent = '每批最多可选 50 张图片';
        return;
      }
      draft.push(...files.map(file => ({file,url:URL.createObjectURL(file)})));
      status.textContent = '';
      renderDraft();
    };
    form.addEventListener('click', event => {
      const remove = event.target.closest('[data-remove-draft]');
      if (!remove) return;
      const [item] = draft.splice(Number(remove.dataset.removeDraft),1);
      URL.revokeObjectURL(item.url);
      renderDraft();
    });
    let submitting = false;
    form.onsubmit = async event => {
      event.preventDefault();
      if (!draft.length || submitting) return;
      const data = new FormData(form);
      draft.forEach(item => data.append('photos',item.file));
      const submit = event.submitter;
      submit.disabled = submitting = true;
      picker.disabled = true;
      form.querySelectorAll('[data-remove-draft]').forEach(control => control.disabled = true);
      status.textContent = '正在上传…';
      try {
        await request(taskApi(id) + '/jobs', {method:'POST',body:data});
        drawer.close();
        onSubmitted();
      } catch (error) {
        status.textContent = error.message;
      } finally {
        submitting = false;
        submit.disabled = !draft.length;
        picker.disabled = false;
        form.querySelectorAll('[data-remove-draft]').forEach(control => control.disabled = false);
      }
    };
    drawer.addEventListener('close', () => {
      clearDraft();
      drawer.remove();
    }, {once:true});
  }

  function generationJobs(panel, id, viewControls, canRetry, onSubmitted) {
    panel.innerHTML = `<form class="agent-filters agent-view-filters">${viewControls}<div class="agent-filter-controls">
        <input type="search" name="id" aria-label="任务 ID" placeholder="任务 ID">
        ${Object.entries(jobFilterLabels).map(([field,label]) => `<select name="${field}" aria-label="${label}"><option value="">全部${label}</option></select>`).join('')}
        <button type="reset" class="agent-button">重置</button>
      </div></form><div class="agent-drawer-heading" data-job-heading hidden>
        <button type="button" class="agent-button" data-job-back hidden>‹ 返回任务列表</button><h3>任务图片</h3>
      </div>
      <p class="agent-job-message" data-job-message role="status" hidden></p>
      <div class="agent-results" aria-live="polite">正在加载…</div>
      <div class="agent-job-photos" aria-live="polite" hidden></div>`;
    const body = panel.querySelector('.agent-results');
    let previous, listedJobs = [], photoRequest;
    const form = panel.querySelector('form');
    function updateOptions() {
      for (const [field, label] of Object.entries(jobFilterLabels)) {
        const select = form.elements[field];
        const selected = select.value;
        const values = new Set(listedJobs.map(job => job[field] ?? ''));
        if (selected) values.add(selected === '__no_result__' ? '' : selected);
        const options = [...values].sort().flatMap(value => {
          if (!value && field !== 'result') return [];
          const text = field === 'state' ? jobStateLabels[value] : field === 'result' ? jobResultLabels[value] : value;
          return [new Option(text || value, value || '__no_result__')];
        });
        select.replaceChildren(new Option('全部' + label, ''), ...options);
        select.value = selected;
      }
    }
    function renderJobs() {
      const query = form.elements.id.value.trim().toLowerCase();
      const matches = listedJobs.filter(job =>
        (job.displayId.toLowerCase().includes(query) || job.id.toLowerCase().includes(query)) &&
        Object.keys(jobFilterLabels).every(field => {
          const value = form.elements[field].value;
          return !value || (job[field] ?? '') === (value === '__no_result__' ? '' : value);
        })
      );
      body.innerHTML = jobTable(matches, canRetry());
    }
    form.addEventListener('submit', event => event.preventDefault());
    form.addEventListener('input', () => { if (previous !== undefined) renderJobs(); });
    form.addEventListener('reset', () => setTimeout(() => { if (previous !== undefined) renderJobs(); }, 0));
    const photoPanel = panel.querySelector('.agent-job-photos');
    const heading = panel.querySelector('[data-job-heading]');
    const back = panel.querySelector('[data-job-back]');
    back.onclick = () => {
      const jobId = photoRequest?.id;
      photoRequest = undefined;
      photoPanel.hidden = back.hidden = true;
      body.hidden = false;
      heading.hidden = true;
      form.querySelector('.agent-filter-controls').hidden = false;
      [...body.querySelectorAll('[data-job-view]')].find(button => button.dataset.jobView === jobId)?.focus();
    };
    async function refresh() {
      if (photoRequest) return;
      try {
        const {jobs} = await request(taskApi(id) + '/jobs');
        if (!panel.isConnected || photoRequest) return;
        const allowRetry = canRetry();
        const key = JSON.stringify([jobs, allowRetry]);
        if (key === previous) return;
        previous = key;
        const realCount = jobs.filter(job => !job.id.startsWith('DEMO-')).length;
        listedJobs = jobs.map((job,index) => ({...job, displayId:jobDisplayId(job, id, realCount-index)}));
        updateOptions();
        renderJobs();
      } catch (error) {
        if (panel.isConnected && !photoRequest) {
          previous = undefined;
          body.textContent = error.message;
        }
      }
    }
    body.addEventListener('click', async event => {
      const output = event.target.closest('[data-job-output]');
      if (output) {
        const job = listedJobs.find(entry => entry.id === output.dataset.outputJobId);
        if (job) showJobOutput(id, job.id, job.displayId, output.dataset.jobOutput);
        return;
      }
      const control = event.target.closest('[data-job-view],[data-job-retry]');
      if (!control) return;
      const {jobView, jobRetry} = control.dataset;
      const path = taskApi(id) + '/jobs/' + encodeURIComponent(jobView || jobRetry);
      const message = panel.querySelector('[data-job-message]');
      message.hidden = true;
      control.disabled = true;
      try {
        if (jobRetry) {
          await post(path + '/retry', {});
          await refresh();
          onSubmitted();
          return;
        }
        const index = listedJobs.findIndex(job => job.id === jobView);
        if (index < 0) return;
        const job = listedJobs[index];
        const requestToken = {id:jobView};
        photoRequest = requestToken;
        body.hidden = true;
        back.hidden = photoPanel.hidden = false;
        heading.hidden = false;
        form.querySelector('.agent-filter-controls').hidden = true;
        photoPanel.textContent = '正在加载…';
        back.focus();
        try {
          const {photos} = await request(path + '/photos');
          if (!panel.isConnected || photoRequest !== requestToken) return;
          const displayId = job.displayId;
          photoPanel.innerHTML = `<p class="agent-job-photo-summary">任务 ${esc(displayId)} · ${esc(job.workspace || '—')} · ${photos.length} 张图片</p>
            ${job.error ? `<p class="agent-job-photo-error">任务失败原因 · ${esc(job.error)}</p>` : ''}
            ${photos.length ? `<div class="agent-job-photo-grid">${photos.map(({url},i) =>
              `<figure><button type="button" class="agent-reference" data-photo="${esc(url)}" aria-label="查看图片 ${i+1}"><img src="${esc(url)}" alt="" loading="lazy"></button>
                <figcaption>图片 ${i+1}</figcaption></figure>`).join('')}</div>` : '<p>暂无图片</p>'}`;
        } catch (error) {
          if (panel.isConnected && photoRequest === requestToken) photoPanel.textContent = error.message;
        }
      } catch (error) {
        if (panel.isConnected) {
          message.textContent = error.message;
          message.hidden = false;
        }
      } finally {
        control.disabled = false;
      }
    });
    const timer = setInterval(() => {
      if (!panel.isConnected) clearInterval(timer);
      else if (!document.hidden) refresh();
    }, 3500);
    refresh();
  }

  function taskDetail(root, id, admin) {
    taskPanels.get(root)?.cancel();
    const marker = document.createElement('div');
    marker.className = 'agent-panel';
    root.replaceChildren(marker);
    marker.textContent = '正在加载采集指令…';
    let selected = 'instructions', status, current, dirty = true, loading = false;
    async function load() {
      if (loading) return;
      loading = true;
      try {
        const data = await request(taskApi(id));
        if (!marker.isConnected) return;
        const changed = JSON.stringify(data) !== JSON.stringify(current);
        current = data;
        status = data.generation.status;
        if (changed || dirty) draw();
      } catch (error) {
        if (marker.isConnected) marker.textContent = error.message;
      } finally {
        loading = false;
      }
    }
    function draw() {
      dirty = false;
      const jobsPanel = selected === 'jobs' ? marker.querySelector('.agent-inline-jobs') : null;
      const isInstruction = selected === 'instructions';
      const counts = current.job_progress;
      marker.innerHTML = `<section class="agent-generation-summary" aria-label="Agent生成指令任务">
        <h3>Agent生成指令任务</h3>
        <dl class="agent-generation-metrics">${Object.entries(jobStates).map(([key,label]) =>
          `<div data-state="${key}"><dt>${label}</dt><dd>${counts[key]} <small>个</small></dd></div>`).join('')}
        </dl>
        <div class="agent-generation-actions">
          ${current.open && current.published ? button('生成指令','create-job') : ''}
        </div>
        ${status === 'failed' ? `<div class="agent-generation-error"><span role="status">${esc(statusText(current.generation))}</span>
          ${admin ? button('重试生成','retry') : ''}</div>` : ''}
        </section><div class="agent-filter-area"></div>`;
      const viewControls = `<div class="agent-tabs" role="group" aria-label="采集指令视图">
          <button type="button" aria-pressed="${isInstruction}" data-agent-action="instructions">指令 <span class="agent-view-count">${current.instructions.length}</span></button>
          <button type="button" aria-pressed="${selected === 'packages'}" data-agent-action="packages">指令包 <span class="agent-view-count">${current.packages.length}</span></button>
          <button type="button" aria-pressed="${selected === 'jobs'}" data-agent-action="jobs">Agent 生成任务</button>
        </div>`;
      if (selected === 'jobs') {
        const area = marker.querySelector('.agent-filter-area');
        area.innerHTML = '<div class="agent-inline-jobs"></div>';
        const panel = area.querySelector('.agent-inline-jobs');
        if (jobsPanel) {
          jobsPanel.querySelector('.agent-tabs').outerHTML = viewControls;
          panel.replaceWith(jobsPanel);
        } else generationJobs(panel, id, viewControls, () => current.open && current.published, load);
        return;
      }
      const rows = displayRows(isInstruction ? current.instructions : current.packages).map(item => ({
        ...item, status:collectionStatus(item.status),
        ...(isInstruction ? {type:'Agent 指令',scene:current.scene} : {})
      }));
      filters(marker.querySelector('.agent-filter-area'), isInstruction ? instructions : packages, rows,
        isInstruction ? ['id','name','workspace','props','status'] : ['id','name','status'], viewControls);
    }
    marker.addEventListener('click', async event => {
      const action = event.target.closest('[data-agent-action]');
      if (!action) return;
      if (action.dataset.agentAction === 'create-job') {
        createJobDrawer(current, load);
      } else if (action.dataset.agentAction === 'retry') {
        action.disabled = true;
        try {
          await post(taskApi(id) + '/retry', {});
          await load();
        } catch (error) {
          marker.querySelector('[role=status]').textContent = error.message;
        } finally {
          action.disabled = false;
        }
      } else {
        selected = action.dataset.agentAction;
        draw();
      }
    });
    const cancel = poll(marker, load, () => current?.job_progress.waiting || current?.job_progress.queued || current?.job_progress.processing ? 'generating' : status);
    taskPanels.set(root, {cancel, load});
    load();
  }
  window.CollectionAgent = {taskDetail, refresh: root => taskPanels.get(root)?.load(), edgeProps, filterEdgePackages, activeEdgePackages};

  function displayRows(rows) {
    return rows.map(row => ({...row, id:row.display_id}));
  }

  async function instructionDetail(root) {
    const task = await request(taskApi(query.get('task') || ''));
    const item = task.instructions.find(row => row.display_id === query.get('instruction'));
    if (!item) throw Error('未找到该指令');
    root.innerHTML = `<a class="s026-back-link" href="${instructionList}">‹ 返回 Agent 指令列表</a>
      <h2 class="agent-detail-title">${esc(item.name)}</h2>
      <div class="agent-detail-section"><h3>基础信息</h3><dl class="agent-detail-fields">
        ${[['指令 ID',esc(item.display_id)],['指令迭代',esc(item.iteration)],['场景',esc(task.scene)],
        ['工作区',esc(item.workspace)],['所属采集任务',taskLink(task.id)],['难度',esc(item.difficulty)],
        ['镜像',esc(item.mirror)],['道具',list(item.props)],['标签',list(item.tags)]].map(([label,value]) =>
          `<div><dt>${label}</dt><dd>${value || '—'}</dd></div>`).join('')}</dl></div>
      <div class="agent-detail-section"><h3>指令描述</h3><p class="agent-description">${esc(item.description || '—')}</p></div>
      <div class="agent-detail-section"><h3>参考图</h3>${refs(item.references)}</div>`;
  }

  async function catalog(root, kind) {
    if (kind === 'instructions' && query.has('instruction')) return instructionDetail(root);
    const data = await request('/agent/catalog');
    const fields = kind === 'instructions' ?
      [['id','指令 ID'],['name','指令名称'],['iteration','指令迭代'],['scene','场景'],['workspace','工作区']] :
      packages;
    const rows = data.tasks.flatMap(task => displayRows(task[kind]).map(item =>
      ({...item, scene:task.scene, taskId:task.id, details:{task:task.id,id:item.id}})));
    const columns = [...fields, ['taskId','所属采集任务']];
    if (kind === 'instructions') columns.push(['details','操作']);
    filters(root, columns, rows,
      kind === 'instructions' ? ['id','name','iteration'] : ['id','name','status']);
  }

  let edgeTasks = [];
  function visibleEdgePackages(zone) {
    return edgeTasks.flatMap(task => task.packages
      .filter(pkg => (!zone || pkg.workspaces.includes(zone)))
      .map(pkg => ({task, pkg})));
  }
  function edgeProps(zone) {
    return visibleEdgePackages(zone).flatMap(({pkg}) => pkg.props);
  }
  function activeEdgePackages() {
    return visibleEdgePackages().filter(({pkg}) => pkg.claimed && pkg.status === '采集中')
      .map(({task,pkg}) => ({id:String(pkg.display_id),name:pkg.name,url:hrefEdge(task.id,pkg.id)}));
  }
  function filterEdgePackages(zone, prop = '', query = '') {
    const root = document.querySelector('[data-agent-page=edge-queue]');
    if (!root) return null;
    const available = visibleEdgePackages(zone);
    const matchesProps = pkg => !prop || pkg.props.includes(prop);
    const entries = available.filter(({pkg}) => String(pkg.display_id).toLowerCase().includes(query) && matchesProps(pkg));
    root.innerHTML = entries.map(({task,pkg}) => `<article class="s026-edge-package" data-package-id="${esc(pkg.display_id)}">
      <div class="s026-edge-package-head"><div><div class="s026-edge-identity-line"><span class="s026-code">${esc(pkg.display_id)}</span>
        ${pkg.workspaces.map(w => `<span class="s026-edge-zone">${esc(w)}</span>`).join('')}</div>
        <h3>${esc(pkg.name)}</h3></div><span class="s026-edge-zone">${esc(pkg.status)}</span></div>
      <div class="s026-edge-field"><b>${esc(task.name)}</b><div class="s026-props">${pkg.props.map(prop =>
        `<span class="s026-prop">${esc(prop)}</span>`).join('')}</div></div>
      <div class="s026-package-meta"><span>采集进度 ${esc(pkg.progress)}</span>
        <a class="s026-btn" data-edge-network-required href="${hrefEdge(task.id,pkg.id)}">查看</a></div></article>`).join('');
    return [...root.children];
  }

  function generationPageUrl(taskId, zone, view = 'generate') {
    const params = new URLSearchParams({view});
    if (project) params.set('project',project);
    if (taskId) params.set('task',taskId);
    if (zone) params.set('workspace',zone);
    return '/data/edge-collection?' + params;
  }

  function generationTask(tasks) {
    const fallback = tasks.find(task => task.open && task.demo_fallback);
    const available = tasks.filter(task => task.open && !task.demo_fallback);
    const active = available.filter(task => task.packages.some(pkg => pkg.status === '采集中' && pkg.claimed));
    return active.length === 1 ? active[0] : available.length === 1 ? available[0] : fallback;
  }

  function edgeGenerationHeader(root, href, title) {
    const screen = root.closest('.s026-phone-screen');
    const header = screen.querySelector('.s026-phone-top');
    header.innerHTML = `<a href="${esc(href)}" aria-label="返回">‹</a><b>${title}</b>`;
  }

  async function edgeGenerationPhotos(root, id = query.get('task'), onBack) {
    const backUrl = generationPageUrl(id,query.get('workspace'));
    const phone = root.closest('.s026-phone-screen');
    const scrollBody = root.closest('.s026-phone-body');
    const path = taskApi(id);
    let listVersion, listedJobs = [], selectedJob, listScroll = 0, allowRetry = false, retrying = false;
    root.innerHTML = `<p data-edge-job-message role="status" hidden></p>
      <div class="agent-edge-generation-table">正在加载…</div>
      <article class="agent-edge-job-detail" hidden></article>`;
    const content = root.querySelector('.agent-edge-generation-table');
    const detail = root.querySelector('.agent-edge-job-detail');
    const message = root.querySelector('[data-edge-job-message]');
    function setHeader(title, back) {
      edgeGenerationHeader(root, backUrl, title);
      const link = phone.querySelector('.s026-phone-top a');
      if (back) link.onclick = event => {
        event.preventDefault();
        back();
      };
      return link;
    }
    const listHeader = () => setHeader('生成进度', onBack);
    if (onBack) listHeader().focus();
    else listHeader();

    function retryButton(job) {
      return job.result === 'failed' && job.can_retry && allowRetry
        ? `<button type="button" class="agent-button primary" data-job-retry="${esc(job.id)}">重试</button>` : '';
    }
    function stateLabel(job) {
      const state = job.result || job.state;
      return `<span data-state="${esc(state)}">${esc(jobStates[state] || '已完成')}</span>`;
    }
    function showList() {
      const jobId = selectedJob;
      selectedJob = undefined;
      message.hidden = detail.hidden = true;
      content.hidden = false;
      listHeader();
      if (scrollBody) scrollBody.scrollTop = listScroll;
      [...content.querySelectorAll('[data-job-view]')].find(button => button.dataset.jobView === jobId)?.focus({preventScroll:true});
      refresh();
    }
    async function showDetail(job) {
      if (!selectedJob) listScroll = scrollBody?.scrollTop || 0;
      selectedJob = job.id;
      const selection = job.id;
      message.hidden = content.hidden = true;
      detail.hidden = false;
      setHeader('任务详情', showList).focus();
      if (scrollBody) scrollBody.scrollTop = 0;
      detail.innerHTML = `<div class="agent-edge-job-detail-content">
          <div class="agent-tabs" role="group" aria-label="任务详情内容">
            <button type="button" data-detail-tab="packages" aria-pressed="false">指令包</button>
            <button type="button" data-detail-tab="instructions" aria-pressed="false">指令</button>
            <button type="button" data-detail-tab="photos" aria-pressed="false">任务图片</button>
          </div>
          <div class="agent-edge-job-tab-content" aria-live="polite"></div>
        </div>
        ${job.error ? `<p class="agent-edge-job-error">${esc(job.error)}</p>` : ''}
        ${retryButton(job)}`;
      const tabs = detail.querySelector('.agent-tabs');
      const tabContent = detail.querySelector('.agent-edge-job-tab-content');
      const jobPath = path + '/jobs/' + encodeURIComponent(job.id);
      let activeTab, outputRequest, photoRequest;
      async function selectTab(tab) {
        activeTab = tab;
        tabs.querySelectorAll('[data-detail-tab]').forEach(button =>
          button.setAttribute('aria-pressed', String(button.dataset.detailTab === tab)));
        tabContent.textContent = '正在加载…';
        const isCurrent = () => selectedJob === selection && tabContent.isConnected && activeTab === tab;
        try {
          if (tab === 'photos') {
            if (job.can_view) photoRequest ||= request(jobPath + '/photos');
            const photos = job.can_view ? (await photoRequest).photos : [];
            if (!isCurrent()) return;
            tabContent.innerHTML = photos.length ? `<div class="agent-edge-job-thumbs">${photos.map(({url},index) =>
              `<button type="button" class="agent-reference" data-photo="${esc(url)}" aria-label="预览图片 ${index+1}">
                <img src="${esc(url)}" loading="lazy" alt=""></button>`).join('')}</div>` : '<p>暂无图片</p>';
            return;
          }
          if (job.result === 'ready') outputRequest ||= request(jobPath + '/results');
          const items = job.result === 'ready' ? (await outputRequest)[tab] : [];
          if (!isCurrent()) return;
          const packages = tab === 'packages';
          tabContent.innerHTML = items.map(item => {
            if (!packages) return `<section class="agent-edge-job-output-card">
              <small>指令 ID ${esc(item.display_id)}</small>
              <strong>${esc(item.name)}</strong>
              <p>${esc(item.description || '—')}</p>
            </section>`;
            const search = new URLSearchParams({package_id:item.display_id});
            if (project) search.set('project',project);
            const status = collectionStatus(item.status);
            return `<a class="agent-edge-job-package-row" href="/data/edge-collection?${esc(search)}">
              <div class="agent-edge-job-package-copy">
                <strong>${esc(item.name)}</strong>
                <small>指令包 ID ${esc(item.display_id)}</small>
                <div class="agent-edge-job-package-meta"><span>${item.instruction_count} 条指令</span>
                  <span class="agent-edge-job-package-status" data-status="${esc(status)}">${esc(status)}</span>
                </div>
              </div>
              <span class="agent-edge-job-package-chevron" aria-hidden="true">›</span>
            </a>`;
          }).join('') || `<p>暂无${packages ? '指令包' : '指令'}</p>`;
        } catch (error) {
          if (tab === 'photos') photoRequest = undefined;
          else outputRequest = undefined;
          if (isCurrent()) tabContent.textContent = error.message;
        }
      }
      tabs.onclick = event => {
        const tab = event.target.closest('[data-detail-tab]');
        if (tab) selectTab(tab.dataset.detailTab);
      };
      selectTab('packages');
    }

    async function refresh() {
      if (!root.isConnected || !id || selectedJob) return;
      try {
        const [task, {jobs}] = await Promise.all([request(path), request(path + '/jobs')]);
        if (!root.isConnected || selectedJob) return;
        allowRetry = task.open && task.published;
        const version = JSON.stringify([jobs, allowRetry]);
        if (version === listVersion) return;
        listVersion = version;
        const count = jobs.filter(job => !job.id.startsWith('DEMO-')).length;
        listedJobs = jobs.map((job,index) => ({...job, displayId:jobDisplayId(job,id,count-index)}))
          .sort((left,right) => (Date.parse(right.uploaded_at) || 0) - (Date.parse(left.uploaded_at) || 0));
        content.innerHTML = listedJobs.map(job => `<article class="agent-edge-job-card">
          <div class="agent-edge-job-heading"><strong>${esc(job.displayId)} · ${esc(job.workspace || '未指定工作区')}</strong>${stateLabel(job)}</div>
          <small>${job.images} 张图片${job.result === 'ready' ? ` · ${job.instructions} 条指令 · ${job.packages} 个指令包` : ''}</small>
          <footer class="agent-edge-job-footer">
            <div class="agent-edge-job-created">
              <span>创建用户 ${esc(job.uploaded_by || '—')}</span>
              <span>创建时间 ${job.uploaded_at ? `<time datetime="${esc(job.uploaded_at)}">${esc(formatUploadTime(job.uploaded_at))}</time>` : '—'}</span>
            </div>
            <div class="agent-job-actions"><button type="button" class="agent-button" data-job-view="${esc(job.id)}">查看</button>
              ${retryButton(job)}</div>
          </footer>
        </article>`).join('') || '<p>暂无生成任务</p>';
      } catch (error) {
        if (!root.isConnected || selectedJob) return;
        listVersion = undefined;
        content.textContent = error.message;
      }
    }
    root.onclick = async event => {
      const action = event.target.closest('[data-job-view],[data-job-retry]');
      if (!action) return;
      const {jobView,jobRetry} = action.dataset;
      if (jobView) {
        const job = listedJobs.find(entry => entry.id === jobView);
        if (job) showDetail(job);
        return;
      }
      if (retrying) return;
      retrying = action.disabled = true;
      message.hidden = true;
      try {
        await post(path + '/jobs/' + encodeURIComponent(jobRetry) + '/retry', {});
        if (!root.isConnected) return;
        if (selectedJob === jobRetry) showList();
        else await refresh();
      } catch (error) {
        message.textContent = error.message;
        message.hidden = false;
      } finally {
        retrying = action.disabled = false;
      }
    };
    if (!id) {
      content.textContent = '未找到采集任务';
      return;
    }
    await refresh();
    const timer = setInterval(() => {
      if (!root.isConnected) clearInterval(timer);
      else if (!document.hidden) refresh();
    },3500);
    window.addEventListener('pagehide',() => clearInterval(timer),{once:true});
  }

  async function edgeGeneration(root) {
    const captureLimit = 50;
    edgeGenerationHeader(root, edge, '生成指令');
    root.innerHTML = `<a class="agent-edge-progress-link" data-progress-details hidden>
        <span><strong>生成进度</strong><small role="status">正在加载…</small></span><span class="agent-edge-progress-entry">查看任务 ›</span>
      </a>
      <form class="agent-edge-capture-form">
        <div class="agent-edge-workspace-row"><strong>工作区</strong>
          <button type="button" class="agent-edge-workspace-button" disabled>选择工作区</button>
        </div>
        <section class="agent-edge-captured">
          <div class="agent-edge-capture-heading">
            <h3>本次拍摄 <span data-capture-count>0</span> 张</h3>
            <small>上限 ${captureLimit} 张</small>
          </div>
          <div class="agent-captured-list"></div>
        </section>
        <input type="file" accept="image/*" capture="environment" hidden>
        <p data-camera-message role="status"></p>
        <div class="agent-edge-capture-actions">
          <button type="submit" class="agent-button primary" disabled>拍摄照片</button>
          <button type="button" class="agent-button primary" data-submit-photos hidden disabled>提交</button>
        </div>
      </form>
      <div class="agent-edge-sheet-mask" hidden>
        <section class="agent-edge-sheet" role="dialog" aria-modal="true" aria-label="选择工作区">
          <header><strong>选择工作区</strong><button type="button" class="agent-button" data-sheet-close>取消</button></header>
          <div data-workspace-options></div>
        </section>
      </div>`;
    const form = root.querySelector('form');
    const details = root.querySelector('[data-progress-details]');
    const progress = details.querySelector('[role=status]');
    details.onclick = event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const taskPage = document.createElement('div');
      taskPage.className = 'agent-panel agent-edge-panel';
      taskPage.dataset.agentPage = 'edge-generation-photos';
      root.hidden = true;
      root.after(taskPage);
      edgeGenerationPhotos(taskPage,id,() => {
        taskPage.remove();
        root.hidden = false;
        edgeGenerationHeader(root,edge,'生成指令');
        details.focus();
        refresh();
      });
    };
    const message = root.querySelector('[data-camera-message]');
    const workspaceButton = root.querySelector('.agent-edge-workspace-button');
    const sheet = root.querySelector('.agent-edge-sheet-mask');
    const workspaceOptions = root.querySelector('[data-workspace-options]');
    const picker = form.querySelector('input[type=file]');
    const shoot = form.querySelector('button[type=submit]');
    const submit = form.querySelector('[data-submit-photos]');
    const photos = root.querySelector('.agent-captured-list');
    const drafts = [];
    let task, id, workspace = '', sending = false, refreshing = false, cameraWorkspace = '';
    function render() {
      if (id) details.href = generationPageUrl(id,workspace,'generate-photos');
      const current = drafts.map((entry,index) => ({...entry,index})).filter(entry => entry.workspace === workspace);
      root.querySelector('[data-capture-count]').textContent = current.length;
      photos.innerHTML = current.map((entry,index) => `<div>
        <button type="button" class="agent-reference" data-photo="${esc(entry.url)}" aria-label="预览照片 ${index+1}"><img src="${esc(entry.url)}" alt=""></button>
        <button type="button" class="agent-edge-remove" data-delete-capture="${entry.index}" aria-label="删除照片 ${index+1}" ${sending ? 'disabled' : ''}>×</button></div>`).join('')
        || '<p>还没有拍摄照片</p>';
      workspaceButton.textContent = (workspace || '选择工作区') + (task?.workspaces.length > 1 ? ' ›' : '');
      workspaceButton.disabled = sending || !(task?.workspaces.length > 1);
      shoot.textContent = current.length ? '继续拍摄' : '拍摄照片';
      shoot.classList.toggle('primary', !current.length);
      shoot.disabled = !task?.open || sending || !workspace || current.length >= captureLimit;
      submit.hidden = !current.length;
      submit.textContent = sending ? '正在提交…' : `提交 ${current.length} 张`;
      submit.disabled = !task?.open || sending || !current.length || task.generation.status === 'generating';
    }
    function closeSheet() {
      sheet.hidden = true;
      form.inert = details.inert = false;
      workspaceButton.focus();
    }
    workspaceButton.onclick = () => {
      workspaceOptions.innerHTML = task.workspaces.map(value => `<button type="button" data-workspace="${esc(value)}"
        aria-pressed="${value === workspace}">${esc(value)} ${value === workspace ? '✓' : ''}</button>`).join('');
      sheet.hidden = false;
      form.inert = details.inert = true;
      (workspaceOptions.querySelector('[aria-pressed=true]') || workspaceOptions.querySelector('button'))?.focus();
    };
    sheet.onclick = event => {
      const option = event.target.closest('[data-workspace]');
      if (option) {
        workspace = option.dataset.workspace;
        render();
        closeSheet();
      } else if (event.target === sheet || event.target.closest('[data-sheet-close]')) closeSheet();
    };
    sheet.onkeydown = event => {
      if (event.key === 'Escape') {
        event.preventDefault();
        closeSheet();
      }
      if (event.key === 'Tab') {
        const buttons = [...sheet.querySelectorAll('button')];
        const from = event.shiftKey ? buttons.at(0) : buttons.at(-1);
        if (document.activeElement === from) {
          event.preventDefault();
          (event.shiftKey ? buttons.at(-1) : buttons.at(0)).focus();
        }
      }
    };
    async function refresh() {
      if (!id || refreshing) return;
      refreshing = true;
      try {
        const latest = await request(taskApi(id));
        if (JSON.stringify(latest) === JSON.stringify(task)) return;
        task = latest;
        if (!task.workspaces.includes(workspace)) {
          const initial = query.get('workspace');
          workspace = task.workspaces.includes(initial) ? initial : task.workspaces.length === 1 ? task.workspaces[0] : '';
        }
        const counts = task.job_progress;
        const statuses = [[counts.waiting,'排队中'],[counts.processing,'处理中'],[counts.queued,'待处理'],
          [counts.ready,'成功'],[counts.failed,'失败',true]];
        progress.innerHTML = statuses.filter(([count]) => count).map(([count,label,failed]) =>
          `<span${failed ? ' class="agent-edge-job-error"' : ''}>${label} ${count}</span>`).join(' · ') || '暂无生成任务';
        details.hidden = false;
        render();
      } catch (error) {
        message.textContent = error.message;
      } finally {
        refreshing = false;
      }
    }
    photos.onclick = event => {
      const control = event.target.closest('[data-delete-capture]');
      if (!control || sending) return;
      const [removed] = drafts.splice(Number(control.dataset.deleteCapture),1);
      URL.revokeObjectURL(removed.url);
      render();
    };
    form.onsubmit = event => {
      event.preventDefault();
      if (shoot.disabled) return;
      cameraWorkspace = workspace;
      picker.value = '';
      picker.click();
    };
    picker.onchange = () => {
      const file = picker.files[0];
      if (!file || !cameraWorkspace) return;
      drafts.push({file,url:URL.createObjectURL(file),workspace:cameraWorkspace});
      message.textContent = '';
      render();
    };
    submit.onclick = async () => {
      const current = drafts.filter(entry => entry.workspace === workspace);
      if (submit.disabled || !current.length) return;
      const data = new FormData();
      data.set('workspace',workspace);
      current.forEach(entry => data.append('photos',entry.file));
      sending = true;
      render();
      try {
        await request(taskApi(id) + (task.demo_fallback ? '/jobs' : '/photos'),{method:'POST',body:data});
        current.forEach(entry => {
          drafts.splice(drafts.indexOf(entry),1);
          URL.revokeObjectURL(entry.url);
        });
        message.textContent = '已提交，等待处理';
        await refresh();
      } catch (error) {
        message.textContent = error.message;
      } finally {
        sending = false;
        render();
      }
    };
    id = query.get('task') || generationTask((await request('/agent/catalog?edge=1')).tasks)?.id;
    if (!id) {
      location.replace(edge);
      return;
    }
    await refresh();
    const timer = setInterval(() => { if (!document.hidden) refresh(); },3500);
    window.addEventListener('pagehide',() => {
      clearInterval(timer);
      drafts.forEach(entry => URL.revokeObjectURL(entry.url));
    },{once:true});
  }

  function edgeQueue() {
    const progress = document.getElementById('s026EdgeAgentProgress');
    const camera = document.getElementById('s026EdgePhotoButton');
    let loading = false, initial = true;
    async function refresh() {
      if (loading) return;
      loading = true;
      try {
        const {tasks} = await request('/agent/catalog?edge=1');
        progress.removeAttribute('data-error');
        if (JSON.stringify(tasks) !== JSON.stringify(edgeTasks)) {
          edgeTasks = tasks;
          window.s026RenderEdge();
        }
        const generating = tasks.filter(task => task.generation.status === 'generating');
        const text = generating.map(task => `${task.name} · ${statusText(task.generation)}`).join('；');
        if (progress.textContent !== text) progress.textContent = text;
        progress.hidden = !generating.length;
      } catch {
        if (!progress.hasAttribute('data-error')) {
          progress.dataset.error = '';
          progress.textContent = '暂时无法刷新 Agent 指令包';
        }
        progress.hidden = false;
      } finally {
        loading = false;
        if (initial) window.dispatchEvent(new Event('s026-edge-packages-loaded'));
        initial = false;
      }
    }
    camera.addEventListener('click', event => {
      event.preventDefault();
      location.assign(generationPageUrl(generationTask(edgeTasks)?.id,window.s026EdgeZone));
    });
    const timer = setInterval(() => { if (!document.hidden) refresh(); }, 3500);
    window.addEventListener('pagehide', () => clearInterval(timer), {once:true});
    refresh();
  }

  function edgeTask(root, id) {
    const preferredPackage = query.get('package');
    let current, claimedId = '', loading = false, started;
    async function load() {
      if (loading) return;
      loading = true;
      try {
        const next = await request(taskApi(id));
        if (JSON.stringify(current) !== JSON.stringify(next)) {
          current = next;
          draw();
        }
      } catch (error) {
        root.textContent = error.message;
      } finally {
        loading = false;
      }
    }
    function draw() {
      const active = current.packages.find(pkg => pkg.id === claimedId);
      const expanded = new Set([...root.querySelectorAll('details[open]')].map(item => item.dataset.instruction));
      const packages = preferredPackage ? current.packages.filter(pkg => pkg.id === preferredPackage) : current.packages;
      const messages = `<p role="status">${esc(statusText(current.generation))}</p>`;
      root.innerHTML = `<div class="agent-edge"><a href="${edge}">‹ 返回指令包列表</a>
        <h2>${esc(current.name)}</h2>${messages}
                ${current.open ? `<a class="agent-button" href="${esc(generationPageUrl(id))}">生成指令</a>` : ''}
        <section class="agent-card"><h3>${active ? esc(active.name) : '指令包'}</h3>
          ${active ? button('返回指令包列表','back') : packages.map(pkg => `<div class="agent-package">
            <div><strong>${esc(pkg.name)}</strong><small>${esc(pkg.status)} · ${esc(pkg.progress)} · ${list(pkg.props)}</small></div>
            <button type="button" class="agent-button" data-claim="${esc(pkg.id)}" ${!current.open || pkg.status === '已完成' ? 'disabled' : ''}>${pkg.claimed ? '继续采集' : '领取'}</button></div>`).join('') || '<p>暂无可领取指令包</p>'}
          ${active ? current.instructions.filter(i => active.instruction_ids.includes(i.id)).map(i =>
            `<details class="agent-instruction" data-instruction="${esc(i.id)}" ${expanded.has(i.id) ? 'open' : ''}><summary>${esc(i.name)} · ${esc(i.progress)}</summary>
             <p>${esc(i.workspace)} · ${esc(i.status)}</p><p>${esc(i.description)}</p>${refs(i.references)}
             ${current.demo && (current.open || started?.instruction === i.id) && i.status !== '已采满' ? `<button type="button" class="agent-button" data-record="${esc(i.id)}" ${started && started.instruction !== i.id ? 'disabled' : ''}>${started?.instruction === i.id ? '提交演示采集' : '开始演示采集'}</button>` : ''}</details>`).join('') : ''}
        </section></div>`;
    }
    root.addEventListener('click', async event => {
      const claim = event.target.closest('[data-claim]');
      const record = event.target.closest('[data-record]');
      if (event.target.closest('[data-agent-action=back]')) {
        claimedId = '';
        draw();
      }
      if (!claim && !record) return;
      if (window.s026RequireEdgeNetwork && !window.s026RequireEdgeNetwork()) return;
      const control = claim || record;
      control.disabled = true;
      try {
        if (claim) {
          await post(taskApi(id) + '/packages/' + encodeURIComponent(claim.dataset.claim) + '/claim', {});
          claimedId = claim.dataset.claim;
        } else {
          const instruction = record.dataset.record, path = '/tasks/' + encodeURIComponent(id) + '/recordings';
          if (started?.instruction === instruction) {
            await post(path + '/' + encodeURIComponent(started.recording) + '/upload-complete', {collection_result:'success', seconds:30});
            started = null;
          } else {
            const recording = 'AGENT-' + crypto.randomUUID();
            await post(path + '/start', {id:recording, agent_instruction_id:instruction, agent_package_id:claimedId,
              operator:'演示采集员', device:'UDAS-DEMO', agent_demo:true});
            started = {instruction, recording};
          }
        }
        draw();
        await load();
      } catch (error) {
        root.querySelector('[role=status]').textContent = error.message;
      } finally {
        control.disabled = false;
      }
    });
    poll(root, load, () => current?.generation.status);
    load();
  }
  const page = document.querySelector('[data-agent-page]');
  if (page) {
    const kind = page.dataset.agentPage;
    if (kind === 'edge-queue') edgeQueue();
    else if (kind === 'edge-generation-photos') edgeGenerationPhotos(page);
    else if (kind === 'edge-generation') edgeGeneration(page).catch(error => {page.textContent = error.message;});
    else if (kind === 'edge') edgeTask(page, query.get('task'));
    else catalog(page, kind).catch(error => {page.textContent = error.message;});
  }
})();
