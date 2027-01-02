// ---------- tiny helpers ----------
const API_PREFIX = location.pathname.replace(/\/admin.*$/, '');
const $ = (sel) => document.querySelector(sel);
const show = (el) => el.classList.remove('hidden');
const hide = (el) => el.classList.add('hidden');


function getToken() { return localStorage.getItem('access_token'); }
function setToken(t) { localStorage.setItem('access_token', t); }
function clearToken() {
  localStorage.removeItem('access_token');
  localStorage.removeItem('refresh_token');
  localStorage.removeItem('user');
  localStorage.removeItem('school');
}

async function api(path, options = {}) {
  const headers = { 'Content-Type': 'application/json', ...(options.headers || {}) };
  const token = getToken();
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const res = await fetch(API_PREFIX + path, { ...options, headers });
  if (res.status === 401) {
    logout(false);
    throw new Error('Session expired');
  }
  if (!res.ok) {
    let detail = res.statusText;
    try { const j = await res.json(); detail = j.detail || detail; } catch (_) {}
    throw new Error(detail);
  }
  return res.status === 204 ? null : res.json();
}

// ---------- auth / shell ----------
let currentUser = null;
let currentSchool = null;

async function login(e) {
  e.preventDefault();
  const err = $('#login-error');
  err.textContent = '';

  const username = $('#in-username').value.trim();
  const isSuper = username === 'superadmin';
  const schoolInput = $('#in-school');
  const codeLabel = $('#school-code-label');

  if (isSuper) {
    schoolInput.required = false;
    schoolInput.value = '';
    schoolInput.disabled = true;
    codeLabel.style.display = 'none';
  } else {
    schoolInput.required = true;
    schoolInput.disabled = false;
    codeLabel.style.display = '';
  }

  const body = {
    username,
    password: $('#in-password').value,
    school_code: schoolInput.value.trim(),
  };
  try {
    const data = await api('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify(body),
    });
    setToken(data.access_token);
    localStorage.setItem('refresh_token', data.refresh_token);
    localStorage.setItem('user', JSON.stringify(data.user));
    await bootApp();
  } catch (e) {
    err.textContent = e.message || 'Login failed';
  }
}

async function logout(callApi = true) {
  const refresh = localStorage.getItem('refresh_token');
  if (callApi && refresh) {
    try {
      await api('/api/auth/logout', {
        method: 'POST',
        body: JSON.stringify({ refresh_token: refresh }),
      });
    } catch (_) {}
  }
  clearToken();
  currentUser = null;
  currentSchool = null;
  hide($('#app-shell'));
  show($('#login-screen'));
  location.hash = '';
}

async function bootApp() {
  if (!getToken()) {
    hide($('#app-shell'));
    show($('#login-screen'));
    return;
  }
  try {
    currentUser = await api('/api/users/me');
    if (currentUser.role === 'super_admin') {
      currentSchool = { name: 'Platform', code: '—' };
    } else {
      try {
        currentSchool = await api('/api/schools/me');
      } catch (e) {
        currentSchool = { name: 'Platform', code: '—' };
      }
    }
    localStorage.setItem('user', JSON.stringify(currentUser));
    localStorage.setItem('school', JSON.stringify(currentSchool));
    $('#user-name').textContent = currentUser.full_name;
    $('#school-name').textContent = currentSchool.name;
    $('#school-code').textContent = currentSchool.code;
    hide($('#login-screen'));
    show($('#app-shell'));
    route();
  } catch (e) {
    clearToken();
    hide($('#app-shell'));
    show($('#login-screen'));
  }
}

// ---------- routing (hash-based) ----------
function route() {
  const hash = location.hash.replace(/^#\/?/, '') || 'students';

  if (currentUser && currentUser.role === 'super_admin'
      && !hash.startsWith('schools') && !hash.startsWith('platform-users')) {
    location.hash = '#/schools';
    return;
  }

  const parts = hash.split('/');

  const base = parts[0];
  const id = parts[1] || null;

  document.querySelectorAll('.sidebar a').forEach((a) => {
    a.classList.toggle('active', a.dataset.route === base);
  });

    // role-based menu
  const isAdmin = currentUser && ['admin', 'super_admin'].includes(currentUser.role);
  const isSuper = currentUser && currentUser.role === 'super_admin';
  const isFinance = currentUser && currentUser.role === 'finance';
  const isTeacher = currentUser && currentUser.role === 'teacher';
  document.querySelectorAll('.sidebar a').forEach((a) => {
    const isSuperOnly = a.hasAttribute('data-superadmin-only');
    const isAdminOnly = a.hasAttribute('data-admin-only');
    const financeAllowed = a.hasAttribute('data-finance-allowed');
    const teacherAllowed = a.hasAttribute('data-teacher-allowed');
    if (isSuper) {
      a.style.display = isSuperOnly ? '' : 'none';
    } else if (isSuperOnly) {
      a.style.display = 'none';
    } else if (isAdminOnly && !isAdmin && !(isFinance && financeAllowed) && !(isTeacher && teacherAllowed)) {
      a.style.display = 'none';
    } else {
      a.style.display = '';
    }
  });
  const content = $('#content');
  content.innerHTML = '<p class="muted">Loading…</p>';
  if (base === 'schools') return renderSchools(content);
  if (base === 'platform-users') return renderPlatformUsers(content);
  if (base === 'students') return renderStudents(content);
  if (base === 'users') return renderUsers(content);
  if (base === 'comments') return renderComments(content);
  if (base === 'staff') return renderStaff(content);
  if (base === 'attendance') return renderAttendance(content);
  if (base === 'reports') return renderReports(content);
  if (base === 'homework') return renderHomework(content);
  if (base === 'topics') return renderTopics(content);
  if (base === 'exams' && !id) return renderExams(content);
  if (base === 'exams' && id && parts[2] === 'scores') return renderScores(content, id);
  if (base === 'exams' && id && parts[2] === 'results') return renderResults(content, id);
  if (base === 'exams' && id && parts[2] === 'diagnostic') return renderDiagnostic(content, id);
  if (base === 'exams' && id) return renderExamDetail(content, id);
  if (base === 'release') return renderRelease(content);
  if (base === 'school') return renderSchoolProfile(content);
  if (base === 'fees') return renderFees(content);
  if (base === 'kg') return renderKg(content);
  if (base === 'announcements') return renderAnnouncements(content);
  content.innerHTML = '<p>Not found</p>';
}

// ---------- shared constants ----------
const GRADES = [
  ['nursery', 'Nursery'], ['kg', 'KG'], ['preparatory', 'Preparatory'],
  ['grade_1', 'Grade 1'], ['grade_2', 'Grade 2'], ['grade_3', 'Grade 3'],
  ['grade_4', 'Grade 4'], ['grade_5', 'Grade 5'], ['grade_6', 'Grade 6'],
  ['grade_7', 'Grade 7'], ['grade_8', 'Grade 8'], ['grade_9', 'Grade 9'],
  ['grade_10', 'Grade 10'], ['grade_11', 'Grade 11'], ['grade_12', 'Grade 12'],
];
const gradeOptions = (selected) =>
  GRADES.map(([v, l]) => `<option value="${v}"${v === selected ? ' selected' : ''}>${l}</option>`).join('');

const QUESTION_TYPES = [
  ['multiple_choice', 'Multiple choice'],
  ['true_false', 'True / False'],
  ['matching', 'Matching'],
  ['explain', 'Explain'],
];
let editingQuestion = null;
let stuGradeFilter = '';
let stuSectionFilter = '';


// ---------- Students ----------
async function renderStudents(root) {
  try {
    const students = await api('/api/students/');
    const isAdminUser = currentUser && currentUser.role === 'admin';
    const users = isAdminUser ? await api('/api/users/') : [];
    const canManage = currentUser && currentUser.role === 'admin';
    const gradeList = [...new Set(students.map((s) => s.grade_level))]
      .sort((a, b) => GRADES.findIndex((x) => x[0] === a) - GRADES.findIndex((x) => x[0] === b));
    const secList = [...new Set(students.map((s) => s.section || ''))].sort();
    const filtered = students.filter((s) =>
      (!stuGradeFilter || s.grade_level === stuGradeFilter) &&
      (!stuSectionFilter || (s.section || '') === stuSectionFilter));
    root.innerHTML = `
            <h2 class="page-title">Students</h2>
            <div class="card${canManage ? '' : ' hidden'}">
        <h3>Import students (Excel / Word / CSV)</h3>
        <div class="toolbar">
          <input type="file" id="import-file" accept=".csv,.xlsx,.xlsm,.docx" />
          <button class="btn" id="import-preview-btn">Read file</button>
        </div>
        <div id="import-msg" class="msg"></div>
        <div id="import-map" class="hidden">
          <p class="muted" id="import-note"></p>
          <div class="form-row">
            <label>Student name column<select id="map-name"></select></label>
            <label>Gender column<select id="map-gender"></select></label>
            <label>Grade column<select id="map-grade"></select></label>
            <label>Section column<select id="map-section"></select></label>
            <label>Father's / second name column <span class="muted">(optional)</span><select id="map-second"></select></label>
            <label>Student number column<select id="map-number"></select></label>
            <label>Guardian name column<select id="map-gname"></select></label>
            <label>Guardian phone column<select id="map-gphone"></select></label>
            <label>Date of birth column<select id="map-dob"></select></label>
            <label>Arabic name column<select id="map-arabic"></select></label>
            <label>Emirates ID column<select id="map-eid"></select></label>
            <label>Nationality column<select id="map-nationality"></select></label>
            <label>Religion column<select id="map-religion"></select></label>
            <label>Place of birth column<select id="map-pob"></select></label>
            <label>Country of birth column<select id="map-cob"></select></label>
            <label>Passport no. column<select id="map-passport"></select></label>
            <label>Passport expiry column<select id="map-ppexp"></select></label>
            <label>Address column<select id="map-address"></select></label>
            <label>Student of determination column<select id="map-sen"></select></label>
            <label>Guardian Emirates ID column<select id="map-geid"></select></label>
            <label>Guardian nationality column<select id="map-gnat"></select></label>
          </div>
          <div class="form-row" style="margin-top:10px">
            <label>Default grade <span class="muted">(if no grade column)</span>
              <select id="map-grade-default"><option value="">— not used —</option>${gradeOptions('grade_1')}</select>
            </label>
            <label>Default section <span class="muted">(if no section column)</span><input id="map-section-default" placeholder="A" /></label>
            <label>Initial parent password <span class="muted">(optional)</span><input id="map-parent-password" placeholder="min 6 characters" /></label>
          </div>
          <div style="margin-top:10px"><button class="btn" id="import-commit-btn">Import students</button></div>
          <div id="import-preview-table" style="margin-top:10px"></div>
        </div>
      </div>
        <div class="card${canManage ? '' : ' hidden'}">
        <h3>Add student</h3>
        <form id="student-form">
          <div class="form-row">
            <label>Student number<input name="student_number" required /></label>
            <label>Full name<input name="full_name" required /></label>
            <label>Gender
              <select name="gender"><option value="">—</option><option value="male">Male</option><option value="female">Female</option></select>
            </label>
            <label>Grade<select name="grade_level" required>${gradeOptions('grade_1')}</select></label>
            <label>Section<input name="section" placeholder="A" /></label>
            <label>Emergency contact<input name="emergency_contact_name" /></label>
            <label>Emergency phone<input name="emergency_contact_phone" placeholder="0911223344" /></label>
          </div>
          <div class="form-row" style="margin-top:12px">
            <label>Guardian name<input name="g_name" /></label>
            <label>Relationship
              <select name="g_rel"><option value="father">Father</option><option value="mother">Mother</option><option value="other">Other</option></select>
            </label>
            <label>Guardian phone<input name="g_phone" placeholder="0911234567" /></label>
                        <label>Parent username<input name="parent_username" placeholder="parent-tigist" /></label>
            <label>Parent password<input name="parent_password" placeholder="min 6 characters" /></label>
          </div>
          <details style="margin-top:12px">
            <summary class="muted" style="cursor:pointer">Authority fields (KHDA / ADEK / SPEA / MoE) — optional</summary>
            <div class="form-row" style="margin-top:10px">
              <label>Date of birth<input name="birth_date" type="date" /></label>
              <label>Full name (Arabic)<input name="full_name_arabic" /></label>
              <label>Emirates ID<input name="emirates_id" placeholder="784-XXXX-XXXXXXX-X" /></label>
              <label>Nationality<input name="nationality" /></label>
              <label>Religion<input name="religion" /></label>
              <label>Place of birth<input name="place_of_birth" /></label>
              <label>Country of birth<input name="country_of_birth" /></label>
              <label>Passport number<input name="passport_number" /></label>
              <label>Passport expiry<input name="passport_expiry" type="date" /></label>
              <label>Address<input name="address" /></label>
              <label>Student of determination<input type="checkbox" name="is_student_of_determination" /></label>
              <label>SEN category<input name="sen_category" /></label>
              <label>SEN sub-category<input name="sen_sub_category" /></label>
              <label>SEN severity<input name="sen_severity" /></label>
              <label>Has IEP<input type="checkbox" name="has_iep" /></label>
            </div>
          </details>
          <div style="margin-top:14px"><button class="btn" type="submit">Create student</button></div>
          <div id="student-msg" class="msg"></div>
        </form>
      </div>
      <div class="card">
        <h3>Students (${filtered.length}${filtered.length !== students.length ? ' of ' + students.length : ''})</h3>
        <div class="toolbar" style="margin-bottom:8px">
          <label>Grade
            <select id="stu-filter-grade">
              <option value="">All grades</option>
              ${gradeList.map((g) => `<option value="${g}"${stuGradeFilter === g ? ' selected' : ''}>${(GRADES.find(([v]) => v === g) || [g, g])[1]}</option>`).join('')}
            </select>
          </label>
          <label>Section
            <select id="stu-filter-section">
              <option value="">All sections</option>
              ${secList.map((sec) => `<option value="${sec}"${stuSectionFilter === sec ? ' selected' : ''}>${sec || '—'}</option>`).join('')}
            </select>
          </label>
          ${canManage ? `<button type="button" class="btn danger small" id="stu-del-selected">Delete selected</button>` : ''}
        </div>
        <table>
          <thead><tr>${canManage ? '<th><input type="checkbox" id="sel-all" /></th>' : ''}<th>#</th><th>Student no.</th><th>Name</th><th>Grade</th><th>Section</th><th>Guardian</th><th>Active</th>${canManage ? '<th>Actions</th>' : ''}</tr></thead>
          <tbody>
            ${filtered.map((s) => `
              <tr>
                ${canManage ? `<td><input type="checkbox" class="stu-sel" data-id="${s.id}" /></td>` : ''}
                <td>${s.id}</td><td>${s.student_number}</td><td>${s.full_name}</td>
                <td>${(GRADES.find(([v]) => v === s.grade_level) || [s.grade_level, s.grade_level])[1]}</td>
                <td>${s.section || '—'}</td>
                <td>${(s.guardians && s.guardians[0]) ? `${s.guardians[0].full_name} (${s.guardians[0].phone})` : '—'}</td>
                <td>${s.is_active ? '✓' : '✗'}</td>
                ${canManage ? `<td>
                  <button class="btn small" data-edit="${s.id}">Edit</button>
                  ${s.is_active
                    ? `<button class="btn danger small" data-deactivate="${s.id}">Deactivate</button>`
                    : `<button class="btn small" data-activate="${s.id}">Activate</button>`}
                  <button class="btn danger small" data-del-student="${s.id}">Delete</button>
                </td>` : ''}
              </tr>`).join('') || `<tr><td colspan="${canManage ? 9 : 8}" class="muted">No students yet</td></tr>`}
          </tbody>
        </table>
      </div>`;

    $('#student-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const f = new FormData(ev.target);
      const body = {
        student_number: f.get('student_number'),
        full_name: f.get('full_name'),
        gender: f.get('gender') || null,
        grade_level: f.get('grade_level'),
        section: f.get('section') || null,
        emergency_contact_name: f.get('emergency_contact_name') || null,
        emergency_contact_phone: f.get('emergency_contact_phone') || null,
        parent_username: f.get('parent_username') || null,
        parent_password: f.get('parent_password') || null,
        birth_date: f.get('birth_date') || null,
        full_name_arabic: f.get('full_name_arabic') || null,
        emirates_id: f.get('emirates_id') || null,
        nationality: f.get('nationality') || null,
        religion: f.get('religion') || null,
        place_of_birth: f.get('place_of_birth') || null,
        country_of_birth: f.get('country_of_birth') || null,
        passport_number: f.get('passport_number') || null,
        passport_expiry: f.get('passport_expiry') || null,
        address: f.get('address') || null,
        is_student_of_determination: !!f.get('is_student_of_determination'),
        sen_category: f.get('sen_category') || null,
        sen_sub_category: f.get('sen_sub_category') || null,
        sen_severity: f.get('sen_severity') || null,
        has_iep: !!f.get('has_iep'),
        guardians: f.get('g_name') ? [{
          full_name: f.get('g_name'),
          relationship_type: f.get('g_rel'),
          phone: f.get('g_phone'),
        }] : [],
      };
      const msg = $('#student-msg'); msg.textContent = ''; msg.className = 'msg';
      try {
        await api('/api/students/', { method: 'POST', body: JSON.stringify(body) });
        msg.textContent = 'Student created';
        renderStudents(root);
      } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
    });

        $('#import-preview-btn').addEventListener('click', async () => {
      const input = $('#import-file');
      const msg = $('#import-msg');
      msg.textContent = ''; msg.className = 'msg';
      if (!input.files || !input.files[0]) { msg.textContent = 'Choose a file first'; msg.className = 'msg err'; return; }
      const fd = new FormData();
      fd.append('file', input.files[0]);
      msg.textContent = 'Reading file…';
      try {
        const res = await fetch(`${API_PREFIX}/api/students/import-file`, {
          method: 'POST',
          headers: { Authorization: `Bearer ${getToken()}` },
          body: fd,
        });
        let data = null;
        try { data = await res.json(); } catch (_) {}
        if (!res.ok) throw new Error((data && data.detail) || res.statusText);

        const cols = data.columns || [];
        const lower = cols.map((c) => String(c || '').toLowerCase());
        const find = (re, skip) => {
          for (let i = 0; i < cols.length; i++) {
            if (skip && skip.includes(i)) continue;
            if (re.test(lower[i])) return i;
          }
          return -1;
        };
        const arabicIdx = find(/arabic|عربي/);
        const gPhone = find(/phone|ስልክ/);
        const gNameIdx = cols.findIndex((c, i) => /guardian|parent|አሳዳጊ/.test(lower[i]) &&
          !/emirates|eid|nationality|phone|mobile/.test(lower[i]));
        const gName = gNameIdx >= 0 ? gNameIdx : -1;
        const skipIdx = [gPhone, gName, arabicIdx].filter((i) => i >= 0);
        let nameIdx = find(/first\s*name|student\s*name|^full\s*name$|^name$|^ስም$/, skipIdx);
        if (nameIdx < 0) nameIdx = find(/name|ስም/, skipIdx);
        const genderIdx = find(/sex|gender|ፆታ/);
        const gradeIdx = find(/grade|class|ክፍል/);
        const sectionIdx = find(/section/);
        const numHard = find(/student\s*(id|no|number)|admission|\bid\b|number/);
        const numIdx = numHard >= 0 ? numHard : find(/^#|^no\.?$|ቁጥር/);
        const secondIdx = find(/father|second|middle|surname|last\s*name/);
        const dobIdx = find(/date of birth|birth\s*date|\bdob\b/);
        const eidIdx = find(/^emirates|emirates\s*id/);
        const natIdx = find(/^nationality/);
        const relIdx = find(/religion/);
        const pobIdx = find(/place of birth/);
        const cobIdx = find(/country of birth/);
        const ppIdx = find(/passport\s*(no|number)/);
        const ppxIdx = find(/passport\s*expir/);
        const addrIdx = find(/address/);
        const senIdx = find(/determination/);
        const geidIdx = find(/guardian.*(emirates|eid)/);
        const gnatIdx = find(/guardian.*nationality/);

        const fill = (sel, val) => {
          $(sel).innerHTML = '<option value="">— none —</option>' +
            cols.map((c, i) => `<option value="${i}"${i === val ? ' selected' : ''}>${c || ('Column ' + (i + 1))}</option>`).join('');
        };
        fill('#map-name', nameIdx);
        fill('#map-second', secondIdx);
        fill('#map-gender', genderIdx);
        fill('#map-grade', gradeIdx);
        fill('#map-section', sectionIdx);
        fill('#map-number', numIdx);
        fill('#map-gname', gName);
        fill('#map-gphone', gPhone);
        fill('#map-dob', dobIdx);
        fill('#map-arabic', arabicIdx);
        fill('#map-eid', eidIdx);
        fill('#map-nationality', natIdx);
        fill('#map-religion', relIdx);
        fill('#map-pob', pobIdx);
        fill('#map-cob', cobIdx);
        fill('#map-passport', ppIdx);
        fill('#map-ppexp', ppxIdx);
        fill('#map-address', addrIdx);
        fill('#map-sen', senIdx);
        fill('#map-geid', geidIdx);
        fill('#map-gnat', gnatIdx);

        $('#import-note').textContent = `${data.row_count} data row(s) found in ${data.note}.`;
        $('#import-preview-table').innerHTML = `
          <table>
            <thead><tr>${cols.map((c) => `<th>${c || ''}</th>`).join('')}</tr></thead>
            <tbody>${(data.sample_rows || []).map((r) => `<tr>${cols.map((_, i) => `<td>${r[i] == null ? '' : r[i]}</td>`).join('')}</tr>`).join('')}</tbody>
          </table>`;
        show($('#import-map'));
        msg.textContent = 'Check the column mapping below, then press Import students.';
      } catch (e) {
        msg.textContent = e.message; msg.className = 'msg err';
      }
    });

    $('#import-commit-btn').addEventListener('click', async () => {
      const input = $('#import-file');
      const msg = $('#import-msg');
      const val = (sel) => ($(sel).value === '' ? null : Number($(sel).value));
      const mapping = {
        name: val('#map-name'),
        second_name: val('#map-second'),
        gender: val('#map-gender'),
        grade: val('#map-grade'),
        section: val('#map-section'),
        student_number: val('#map-number'),
        guardian_name: val('#map-gname'),
        guardian_phone: val('#map-gphone'),
        birth_date: val('#map-dob'),
        full_name_arabic: val('#map-arabic'),
        emirates_id: val('#map-eid'),
        nationality: val('#map-nationality'),
        religion: val('#map-religion'),
        place_of_birth: val('#map-pob'),
        country_of_birth: val('#map-cob'),
        passport_number: val('#map-passport'),
        passport_expiry: val('#map-ppexp'),
        address: val('#map-address'),
        is_student_of_determination: val('#map-sen'),
        guardian_emirates_id: val('#map-geid'),
        guardian_nationality: val('#map-gnat'),
      };
      if (mapping.name === null) { msg.textContent = 'Choose the column that holds the student name'; msg.className = 'msg err'; return; }
      const fd = new FormData();
      fd.append('file', input.files[0]);
      fd.append('mapping', JSON.stringify(mapping));
      fd.append('grade_default', $('#map-grade-default').value || '');
      fd.append('section_default', $('#map-section-default').value || '');
      const pw = $('#map-parent-password').value.trim();
      if (pw) fd.append('parent_password', pw);
      msg.textContent = 'Importing…';
      try {
        const res = await fetch(`${API_PREFIX}/api/students/import-file`, {
          method: 'POST',
          headers: { Authorization: `Bearer ${getToken()}` },
          body: fd,
        });
        let data = null;
        try { data = await res.json(); } catch (_) {}
        if (!res.ok) throw new Error((data && data.detail) || res.statusText);
        alert(`Imported ${data.created} student(s), skipped ${data.skipped}` +
          (data.errors && data.errors.length ? `\n\n${data.errors.join('\n')}` : ''));
        renderStudents(root);
      } catch (e) {
        msg.textContent = e.message; msg.className = 'msg err';
      }
    });

    document.querySelectorAll('[data-edit]').forEach((b) => b.addEventListener('click', () => {
      const s = students.find((x) => String(x.id) === b.dataset.edit);
      const parentUsers = users.filter((u) => u.role === 'parent');
      const parentUserOptions = (selected) => `
        <option value="">— none —</option>
        ${parentUsers.map((u) => `<option value="${u.id}"${String(u.id) === String(selected) ? ' selected' : ''}>${u.username} (${u.full_name})</option>`).join('')}`;
      openModal(`
        <h3>Edit student</h3>
        <div style="display:flex;align-items:center;gap:12px;margin-bottom:14px">
          <img id="stu-photo-img" src="${s.photo_url || ''}" alt="" style="width:52px;height:52px;border-radius:50%;object-fit:cover;background:#eee;${s.photo_url ? '' : 'display:none'}" />
          <input type="file" id="stu-photo-file" accept="image/png,image/jpeg" />
          <button type="button" class="btn small" id="stu-photo-upload">Upload photo</button>
          <span id="stu-photo-msg" class="msg" style="margin:0"></span>
        </div>
        <form id="edit-student-form">
          <div class="form-row">
            <label>Student number<input name="student_number" value="${s.student_number}" required /></label>
            <label>Full name<input name="full_name" value="${s.full_name}" required /></label>
            <label>Gender
              <select name="gender">
                <option value="">—</option>
                <option value="male"${s.gender === 'male' ? ' selected' : ''}>Male</option>
                <option value="female"${s.gender === 'female' ? ' selected' : ''}>Female</option>
              </select>
            </label>
            <label>Grade<select name="grade_level" required>${gradeOptions(s.grade_level)}</select></label>
            <label>Section<input name="section" value="${s.section || ''}" /></label>
            <label>Emergency contact<input name="emergency_contact_name" value="${s.emergency_contact_name || ''}" /></label>
            <label>Emergency phone<input name="emergency_contact_phone" value="${s.emergency_contact_phone || ''}" /></label>
            <label>Date of birth<input name="birth_date" type="date" value="${s.birth_date ? String(s.birth_date).slice(0,10) : ''}" /></label>
            <label>Full name (Arabic)<input name="full_name_arabic" value="${s.full_name_arabic || ''}" /></label>
            <label>Emirates ID<input name="emirates_id" value="${s.emirates_id || ''}" /></label>
            <label>Nationality<input name="nationality" value="${s.nationality || ''}" /></label>
            <label>Religion<input name="religion" value="${s.religion || ''}" /></label>
            <label>Place of birth<input name="place_of_birth" value="${s.place_of_birth || ''}" /></label>
            <label>Country of birth<input name="country_of_birth" value="${s.country_of_birth || ''}" /></label>
            <label>Passport number<input name="passport_number" value="${s.passport_number || ''}" /></label>
            <label>Passport expiry<input name="passport_expiry" type="date" value="${s.passport_expiry ? String(s.passport_expiry).slice(0,10) : ''}" /></label>
            <label>Address<input name="address" value="${s.address || ''}" /></label>
            <label>Student of determination<input type="checkbox" name="is_student_of_determination"${s.is_student_of_determination ? ' checked' : ''} /></label>
            <label>SEN category<input name="sen_category" value="${s.sen_category || ''}" /></label>
            <label>SEN sub-category<input name="sen_sub_category" value="${s.sen_sub_category || ''}" /></label>
            <label>SEN severity<input name="sen_severity" value="${s.sen_severity || ''}" /></label>
            <label>Has IEP<input type="checkbox" name="has_iep"${s.has_iep ? ' checked' : ''} /></label>
          </div>
          <div class="modal-actions">
            <button type="button" class="btn secondary" id="edit-cancel">Cancel</button>
            <button type="submit" class="btn">Save changes</button>
          </div>
                    <div id="edit-msg" class="msg"></div>
        </form>
                <hr style="margin:16px 0" />
        <h4>Guardians</h4>
        <div id="guardian-list"></div>
        <div style="margin-top:10px">
          <button type="button" class="btn secondary small" id="g-new">+ Add another guardian</button>
        </div>
        <div id="g-form-wrap" class="hidden">
          <div class="form-row" style="margin-top:10px">
            <label>Full name<input id="g-name" /></label>
            <label>Relationship
              <select id="g-rel">
                <option value="father">Father</option>
                <option value="mother">Mother</option>
                <option value="other">Other</option>
              </select>
            </label>
            <label>Phone<input id="g-phone" placeholder="0911234567" /></label>
            <label>Email<input id="g-email" type="email" /></label>
            <label>Emirates ID<input id="g-eid" /></label>
            <label>Nationality<input id="g-nationality" /></label>
          </div>
            
          </div>
          <div style="margin-top:10px">
            <button type="button" class="btn small" id="g-save">Save guardian</button>
            <button type="button" class="btn secondary small" id="g-cancel">Cancel</button>
          </div>
        </div>
        <div id="guardian-msg" class="msg"></div>`);
            $('#edit-cancel').addEventListener('click', closeModal);

      $('#stu-photo-upload').addEventListener('click', async () => {
        const input = $('#stu-photo-file');
        const msg = $('#stu-photo-msg');
        msg.textContent = ''; msg.className = 'msg';
        if (!input.files || !input.files[0]) { msg.textContent = 'Choose an image first'; msg.className = 'msg err'; return; }
        const fd = new FormData();
        fd.append('file', input.files[0]);
        msg.textContent = 'Uploading…';
        try {
          const res = await fetch(`${API_PREFIX}/api/students/${s.id}/photo`, {
            method: 'POST',
            headers: { Authorization: `Bearer ${getToken()}` },
            body: fd,
          });
          let data = null; try { data = await res.json(); } catch (_) {}
          if (!res.ok) throw new Error((data && data.detail) || res.statusText);
          s.photo_url = data.photo_url;
          const img = $('#stu-photo-img');
          if (data.photo_url) { img.src = data.photo_url; img.style.display = ''; }
          msg.textContent = 'Uploaded';
        } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
      });

      $('#edit-student-form').addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const f = new FormData(ev.target);
        const body = {
          student_number: f.get('student_number'),
          full_name: f.get('full_name'),
          gender: f.get('gender') || null,
          grade_level: f.get('grade_level'),
          section: f.get('section') || null,
          emergency_contact_name: f.get('emergency_contact_name') || null,
          emergency_contact_phone: f.get('emergency_contact_phone') || null,
          birth_date: f.get('birth_date') || null,
          full_name_arabic: f.get('full_name_arabic') || null,
          emirates_id: f.get('emirates_id') || null,
          nationality: f.get('nationality') || null,
          religion: f.get('religion') || null,
          place_of_birth: f.get('place_of_birth') || null,
          country_of_birth: f.get('country_of_birth') || null,
          passport_number: f.get('passport_number') || null,
          passport_expiry: f.get('passport_expiry') || null,
          address: f.get('address') || null,
          is_student_of_determination: !!f.get('is_student_of_determination'),
          sen_category: f.get('sen_category') || null,
          sen_sub_category: f.get('sen_sub_category') || null,
          sen_severity: f.get('sen_severity') || null,
          has_iep: !!f.get('has_iep'),
        };
        const msg = $('#edit-msg'); msg.textContent = ''; msg.className = 'msg';
                try {
          await api(`/api/students/${s.id}`, { method: 'PUT', body: JSON.stringify(body) });
          closeModal();
          renderStudents(root);
        } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
      });

      // ----- guardians -----
      let editingGuardianId = null;
      const gMsg = () => $('#guardian-msg');

      const guardianRowsHTML = () => {
        if (!s.guardians || !s.guardians.length) return '<p class="muted">No guardians</p>';
        return s.guardians.map((g) => {
          const linked = g.user_id ? users.find((u) => u.id === g.user_id) : null;
          return `
            <div class="question-card">
              <div class="q-head">
                <div>
                  <strong>${g.full_name}</strong> · ${g.relationship_type}
                  <div class="muted">${g.phone}${g.email ? ' · ' + g.email : ''}${linked ? ' · linked: ' + linked.username : ''}</div>
                </div>
                <div class="q-actions">
                  
                  <button type="button" class="btn small" data-gedit="${g.id}">Edit</button>
                  <button type="button" class="btn danger small" data-gdel="${g.id}">Remove</button>
                </div>
              </div>
            </div>`;
        }).join('');
      };

            const resetGuardianForm = () => {
        editingGuardianId = null;
        $('#g-name').value = '';
        $('#g-rel').value = 'father';
        $('#g-phone').value = '';
        $('#g-email').value = '';
        $('#g-eid').value = '';
        $('#g-nationality').value = '';
        
        $('#g-save').textContent = 'Save guardian';
        hide($('#g-cancel'));
        hide($('#g-form-wrap'));
        show($('#g-new'));
      };

      const renderGuardianList = () => {
        $('#guardian-list').innerHTML = guardianRowsHTML();
        document.querySelectorAll('[data-gedit]').forEach((btn) => btn.addEventListener('click', () => {
          const g = s.guardians.find((x) => String(x.id) === btn.dataset.gedit);
          editingGuardianId = g.id;
          $('#g-name').value = g.full_name || '';
          $('#g-rel').value = g.relationship_type || 'father';
          $('#g-phone').value = g.phone || '';
          $('#g-email').value = g.email || '';
          $('#g-eid').value = g.emirates_id || '';
          $('#g-nationality').value = g.nationality || '';
          
          $('#g-save').textContent = 'Save guardian';
          show($('#g-form-wrap'));
          hide($('#g-new'));
          show($('#g-cancel'));
        }));
        document.querySelectorAll('[data-gdel]').forEach((btn) => btn.addEventListener('click', async () => {
          const g = s.guardians.find((x) => String(x.id) === btn.dataset.gdel);
          if (!confirm(`Remove ${g.full_name} from ${s.full_name}?`)) return;
                    try {
            await api(`/api/students/${s.id}/guardians/${g.id}`, { method: 'DELETE' });
            await refreshGuardians();
          } catch (e) { gMsg().textContent = e.message; gMsg().className = 'msg err'; }
        }));
        
      };

      const refreshGuardians = async () => {
        const fresh = await api('/api/students/');
        const ns = fresh.find((x) => String(x.id) === String(s.id));
        s.guardians = ns ? ns.guardians : [];
        renderGuardianList();
      };

      $('#g-new').addEventListener('click', () => {
        resetGuardianForm();
        show($('#g-form-wrap'));
        hide($('#g-new'));
        gMsg().textContent = '';
      });

      $('#g-cancel').addEventListener('click', () => { resetGuardianForm(); gMsg().textContent = ''; });

      $('#g-save').addEventListener('click', async () => {
        const payload = {
          full_name: $('#g-name').value.trim(),
          relationship_type: $('#g-rel').value,
          phone: $('#g-phone').value.trim(),
          email: $('#g-email').value.trim() || null,
          emirates_id: $('#g-eid').value.trim() || null,
          nationality: $('#g-nationality').value.trim() || null,
        };
        const msg = gMsg(); msg.textContent = ''; msg.className = 'msg';
        if (!payload.full_name || !payload.phone) {
          msg.textContent = 'Full name and phone are required';
          msg.className = 'msg err';
          return;
        }
        try {
          if (editingGuardianId) {
            await api(`/api/students/${s.id}/guardians/${editingGuardianId}`, { method: 'PUT', body: JSON.stringify(payload) });
          } else {
            await api(`/api/students/${s.id}/guardians`, { method: 'POST', body: JSON.stringify(payload) });
          }
          resetGuardianForm();
          msg.textContent = 'Saved';
          await refreshGuardians();
        } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
      });

      renderGuardianList();
    }));

    document.querySelectorAll('[data-deactivate]').forEach((b) => b.addEventListener('click', async () => {
      const s = students.find((x) => String(x.id) === b.dataset.deactivate);
      if (!confirm(`Deactivate ${s.full_name}? Their attendance, scores and comments are kept.`)) return;
      try {
        await api(`/api/students/${s.id}`, { method: 'DELETE' });
        renderStudents(root);
      } catch (e) { alert(e.message); }
    }));

        document.querySelectorAll('[data-activate]').forEach((b) => b.addEventListener('click', async () => {
      try {
        await api(`/api/students/${b.dataset.activate}`, {
          method: 'PUT',
          body: JSON.stringify({ is_active: true }),
        });
        renderStudents(root);
            } catch (e) { alert(e.message); }
    }));

    document.querySelectorAll('[data-del-student]').forEach((b) => b.addEventListener('click', async () => {
      const s = students.find((x) => String(x.id) === b.dataset.delStudent);
      if (!s) return;
      if (!confirm(`Delete ${s.full_name} permanently?\n\nTheir guardians, attendance, comments and scores will also be deleted.`)) return;
      try {
        const r = await api('/api/students/bulk-delete', {
          method: 'POST',
          body: JSON.stringify({ student_ids: [s.id] }),
        });
        if (r.failed && r.failed.length) alert('Could not delete — the student has linked records.');
        renderStudents(root);
      } catch (e) { alert(e.message); }
    }));

    $('#stu-filter-grade').addEventListener('change', (ev) => { stuGradeFilter = ev.target.value; renderStudents(root); });
    $('#stu-filter-section').addEventListener('change', (ev) => { stuSectionFilter = ev.target.value; renderStudents(root); });

    if ($('#sel-all')) {
      $('#sel-all').addEventListener('change', (ev) => {
        document.querySelectorAll('.stu-sel').forEach((cb) => { cb.checked = ev.target.checked; });
      });
    }

    if ($('#stu-del-selected')) {
      $('#stu-del-selected').addEventListener('click', async () => {
        const ids = [...document.querySelectorAll('.stu-sel:checked')].map((cb) => Number(cb.dataset.id));
        if (!ids.length) { alert('Tick the students you want to delete first.'); return; }
        if (!confirm(`Delete ${ids.length} student(s) permanently?\n\nTheir guardians, attendance, comments and scores will also be deleted.`)) return;
        try {
          const r = await api('/api/students/bulk-delete', {
            method: 'POST',
            body: JSON.stringify({ student_ids: ids }),
          });
          if (r.failed && r.failed.length) alert(`${r.deleted} deleted — ${r.failed.length} could not be deleted (linked records).`);
          renderStudents(root);
        } catch (e) { alert(e.message); }
      });
    }

    document.querySelectorAll('[data-emergency]').forEach((b) => b.addEventListener('click', () => {
      const s = students.find((x) => String(x.id) === b.dataset.emergency);
      const phones = (s.guardians || []).filter((g) => g.phone)
        .map((g) => ({ name: `${g.full_name} (${g.relationship_type || 'guardian'})`, phone: g.phone }));
      if (s.emergency_contact_phone) {
        phones.push({ name: `${s.emergency_contact_name || 'Emergency contact'} (emergency)`, phone: s.emergency_contact_phone });
      }
      if (!phones.length) { alert('No guardian or emergency phone on record for ' + s.full_name); return; }

      openModal(`
        <h3>Emergency — ${s.full_name}</h3>
        <form id="emerg-form">
          <div class="form-row">
            <label>Contact
              <select name="target">
                ${phones.map((p, i) => `<option value="${i}">${p.name} — ${p.phone}</option>`).join('')}
              </select>
            </label>
          </div>
          <div class="form-row" style="margin-top:10px">
            <label style="grid-column: 1 / -1">Message
              <textarea name="message" rows="3" required>Emergency notice from the school regarding ${s.full_name}. Please contact the school immediately.</textarea>
            </label>
          </div>
          <div class="modal-actions">
            <button type="button" class="btn secondary" id="emerg-cancel">Cancel</button>
            <button type="button" class="btn" data-chan="call">Call</button>
            <button type="button" class="btn" data-chan="whatsapp">WhatsApp</button>
            <button type="button" class="btn" data-chan="sms">SMS</button>
          </div>
          <div id="emerg-msg" class="msg"></div>
        </form>`);
      $('#emerg-cancel').addEventListener('click', closeModal);

      const doAlert = (channel) => {
        const f = new FormData($('#emerg-form'));
        const target = phones[Number(f.get('target'))];
        const message = f.get('message') || '';
        const digits = String(target.phone).replace(/\D/g, '');
        const msg = encodeURIComponent(message);

        if (channel === 'call') window.location.href = `tel:${digits}`;
        else if (channel === 'sms') window.location.href = `sms:${digits}?body=${msg}`;
        else window.open(`https://wa.me/${digits}?text=${msg}`, '_blank');

        api(`/api/students/${s.id}/emergency`, {
          method: 'POST',
          body: JSON.stringify({ channel, phone: target.phone, message }),
        }).catch(() => {});
      };

      document.querySelectorAll('[data-chan]').forEach((btn) => btn.addEventListener('click', () => doAlert(btn.dataset.chan)));
    }));
  } catch (e) {
    root.innerHTML = `<p class="error">${e.message}</p>`;
  }
}


// ---------- Staff ----------
async function renderStaff(root) {
  try {
    const [staff, users, assignments] = await Promise.all([
      api('/api/staff/'),
      api('/api/users/'),
      api('/api/staff/assignments'),
    ]);
    const userById = {};
    users.forEach((u) => { userById[u.id] = u; });
    const linkedUserIds = new Set(staff.map((s) => s.user_id).filter(Boolean));

    root.innerHTML = `
      <h2 class="page-title">Staff</h2>
      <div class="card">
        <h3>Add staff</h3>
        <form id="staff-form">
          <div class="form-row">
            <label>Employee number<input name="employee_number" required /></label>
            <label>Full name<input name="full_name" required /></label>
            <label>Position<input name="position" placeholder="teacher" /></label>
            <label>Phone<input name="phone" placeholder="0911222333" /></label>
            <label>Email<input name="email" type="email" /></label>
            <label>Username<input name="username" placeholder="teacher-alemu" /></label>
            <label>Initial password<input name="password" placeholder="min 6 characters" /></label>
            <label>Emirates ID<input name="emirates_id" /></label>
            <label>Nationality<input name="nationality" /></label>
            <label>Gender
              <select name="gender"><option value="">—</option><option value="male">Male</option><option value="female">Female</option></select>
            </label>
            <label>Date of birth<input name="birth_date" type="date" /></label>
            <label>Qualification<input name="qualification" /></label>
            <label>Teacher licence no.<input name="license_number" /></label>
            <label>Licence expiry<input name="license_expiry" type="date" /></label>
            <label>Joining date<input name="joining_date" type="date" /></label>
          </div>
          <div style="margin-top:14px"><button class="btn" type="submit">Create staff</button></div>
          <div id="staff-msg" class="msg"></div>
        </form>
      </div>
      <div class="card">
        <h3>All staff (${staff.length})</h3>
        <table>
          <thead><tr><th>#</th><th>Employee no.</th><th>Name</th><th>Position</th><th>Phone</th><th>Linked user</th><th>Active</th><th>Actions</th></tr></thead>
          <tbody>
            ${staff.map((s) => `
              <tr>
                <td>${s.id}</td><td>${s.employee_number}</td><td>${s.full_name}</td>
                <td>${s.position || '—'}</td><td>${s.phone || '—'}</td>
                <td>${s.user_id && userById[s.user_id] ? userById[s.user_id].username : '—'}</td>
                <td>${s.is_active ? '✓' : '✗'}</td>
                <td>
                  <button class="btn small" data-edit="${s.id}">Edit</button>
                                    ${s.is_active
                    ? `<button class="btn danger small" data-deactivate="${s.id}">Deactivate</button>`
                    : `<button class="btn small" data-activate="${s.id}">Activate</button>`}
                  <button class="btn secondary small" data-emergency="${s.id}">Emergency</button>
                </td>
              </tr>`).join('') || '<tr><td colspan="8" class="muted">No staff yet</td></tr>'}
          </tbody>
        </table>
      </div>
      <div class="card">
        <h3>Assign staff to a class</h3>
        <form id="assign-form">
          <div class="form-row">
            <label>Staff
              <select name="staff_id" required>
                ${staff.map((s) => `<option value="${s.id}">${s.full_name}</option>`).join('')}
              </select>
            </label>
            <label>Grade<select name="grade_level" required>${gradeOptions('grade_1')}</select></label>
            <label>Section<input name="section" placeholder="A" /></label>
            <label>Subject<input name="subject" placeholder="Math" /></label>
            <label>Academic year<input name="academic_year" placeholder="2026/2027" required /></label>
          </div>
                    <div style="margin-top:14px"><button class="btn" type="submit">Assign</button></div>
          <div id="assign-msg" class="msg"></div>
        </form>
      </div>
      <div class="card">
        <h3>Class assignments (${assignments.length})</h3>
        <table>
          <thead><tr><th>#</th><th>Staff</th><th>Grade</th><th>Section</th><th>Subject</th><th>Year</th><th></th></tr></thead>
          <tbody>
            ${assignments.map((a) => `
              <tr>
                <td>${a.id}</td><td>${a.staff_name}</td>
                <td>${(GRADES.find(([v]) => v === a.grade_level) || [a.grade_level, a.grade_level])[1]}</td>
                <td>${a.section || '—'}</td><td>${a.subject || '—'}</td><td>${a.academic_year}</td>
                <td>
                  <button class="btn small" data-asg-edit="${a.id}">Edit</button>
                  <button class="btn danger small" data-asg-del="${a.id}">Delete</button>
                </td>
              </tr>`).join('') || '<tr><td colspan="7" class="muted">No assignments yet</td></tr>'}
          </tbody>
        </table>
      </div>`;

    $('#staff-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const f = new FormData(ev.target);
      const msg = $('#staff-msg'); msg.textContent = ''; msg.className = 'msg';
      try {
        await api('/api/staff/', { method: 'POST', body: JSON.stringify({
          employee_number: f.get('employee_number'),
          full_name: f.get('full_name'),
          position: f.get('position') || null,
          phone: f.get('phone') || null,
          email: f.get('email') || null,
          username: f.get('username') || null,
          password: f.get('password') || null,
          emirates_id: f.get('emirates_id') || null,
          nationality: f.get('nationality') || null,
          gender: f.get('gender') || null,
          birth_date: f.get('birth_date') || null,
          qualification: f.get('qualification') || null,
          license_number: f.get('license_number') || null,
          license_expiry: f.get('license_expiry') || null,
          joining_date: f.get('joining_date') || null,
        })});
        msg.textContent = 'Staff created';
        renderStaff(root);
      } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
    });

    $('#assign-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const f = new FormData(ev.target);
      const msg = $('#assign-msg'); msg.textContent = ''; msg.className = 'msg';
      try {
        await api('/api/staff/assignments', { method: 'POST', body: JSON.stringify({
          staff_id: Number(f.get('staff_id')),
          grade_level: f.get('grade_level'),
          section: f.get('section') || null,
          subject: f.get('subject') || null,
          academic_year: f.get('academic_year'),
        })});
                renderStaff(root);
      } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
    });

    document.querySelectorAll('[data-asg-edit]').forEach((b) => b.addEventListener('click', () => {
      const a = assignments.find((x) => String(x.id) === b.dataset.asgEdit);
      openModal(`
        <h3>Edit assignment</h3>
        <form id="edit-asg-form">
          <div class="form-row">
            <label>Staff
              <select name="staff_id" required>
                ${staff.map((st) => `<option value="${st.id}"${st.id === a.staff_id ? ' selected' : ''}>${st.full_name}</option>`).join('')}
              </select>
            </label>
            <label>Grade<select name="grade_level" required>${gradeOptions(a.grade_level)}</select></label>
            <label>Section<input name="section" value="${a.section || ''}" /></label>
            <label>Subject<input name="subject" value="${a.subject || ''}" /></label>
            <label>Academic year<input name="academic_year" value="${a.academic_year}" required /></label>
          </div>
          <div class="modal-actions">
            <button type="button" class="btn secondary" id="edit-cancel">Cancel</button>
            <button type="submit" class="btn">Save changes</button>
          </div>
          <div id="edit-msg" class="msg"></div>
        </form>`);
      $('#edit-cancel').addEventListener('click', closeModal);
      $('#edit-asg-form').addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const f = new FormData(ev.target);
        const msg = $('#edit-msg'); msg.textContent = ''; msg.className = 'msg';
        try {
          await api(`/api/staff/assignments/${a.id}`, {
            method: 'PUT',
            body: JSON.stringify({
              staff_id: Number(f.get('staff_id')),
              grade_level: f.get('grade_level'),
              section: f.get('section') || null,
              subject: f.get('subject') || null,
              academic_year: f.get('academic_year'),
            }),
          });
          closeModal();
          renderStaff(root);
        } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
      });
    }));

    document.querySelectorAll('[data-asg-del]').forEach((b) => b.addEventListener('click', async () => {
      if (!confirm('Delete this assignment?')) return;
      try {
        await api(`/api/staff/assignments/${b.dataset.asgDel}`, { method: 'DELETE' });
        renderStaff(root);
      } catch (e) { alert(e.message); }
    }));

    document.querySelectorAll('[data-edit]').forEach((b) => b.addEventListener('click', () => {
      const s = staff.find((x) => String(x.id) === b.dataset.edit);
      const userOptions = users
        .filter((u) => !linkedUserIds.has(u.id) || u.id === s.user_id)
        .map((u) => `<option value="${u.id}"${s.user_id === u.id ? ' selected' : ''}>${u.username} (${u.full_name})</option>`)
        .join('');
      openModal(`
        <h3>Edit staff</h3>
        <form id="edit-staff-form">
          <div class="form-row">
            <label>Employee number<input name="employee_number" value="${s.employee_number}" required /></label>
            <label>Full name<input name="full_name" value="${s.full_name}" required /></label>
            <label>Position<input name="position" value="${s.position || ''}" /></label>
            <label>Phone<input name="phone" value="${s.phone || ''}" /></label>
            <label>Email<input name="email" type="email" value="${s.email || ''}" /></label>
            <label>Linked user
              <select name="user_id">
                <option value="">— none —</option>
                ${userOptions}
              </select>
            </label>
            ${s.user_id ? '' : `<label>Create login — username<input name="username" placeholder="teacher-alemu" /></label>
            <label>Initial password<input name="password" placeholder="min 6 characters" /></label>`}
            <label>Emirates ID<input name="emirates_id" value="${s.emirates_id || ''}" /></label>
            <label>Nationality<input name="nationality" value="${s.nationality || ''}" /></label>
            <label>Gender
              <select name="gender">
                <option value="">—</option>
                <option value="male"${s.gender === 'male' ? ' selected' : ''}>Male</option>
                <option value="female"${s.gender === 'female' ? ' selected' : ''}>Female</option>
              </select>
            </label>
            <label>Date of birth<input name="birth_date" type="date" value="${s.birth_date ? String(s.birth_date).slice(0,10) : ''}" /></label>
            <label>Qualification<input name="qualification" value="${s.qualification || ''}" /></label>
            <label>Teacher licence no.<input name="license_number" value="${s.license_number || ''}" /></label>
            <label>Licence expiry<input name="license_expiry" type="date" value="${s.license_expiry ? String(s.license_expiry).slice(0,10) : ''}" /></label>
            <label>Joining date<input name="joining_date" type="date" value="${s.joining_date ? String(s.joining_date).slice(0,10) : ''}" /></label>
          </div>
          <div class="modal-actions">
            <button type="button" class="btn secondary" id="edit-cancel">Cancel</button>
            <button type="submit" class="btn">Save changes</button>
          </div>
          <div id="edit-msg" class="msg"></div>
        </form>`);
      $('#edit-cancel').addEventListener('click', closeModal);
      $('#edit-staff-form').addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const f = new FormData(ev.target);
        const uid = f.get('user_id');
        const body = {
          employee_number: f.get('employee_number'),
          full_name: f.get('full_name'),
          position: f.get('position') || null,
          phone: f.get('phone') || null,
          email: f.get('email') || null,
          user_id: uid ? Number(uid) : null,
          username: f.get('username') || null,
          password: f.get('password') || null,
          emirates_id: f.get('emirates_id') || null,
          nationality: f.get('nationality') || null,
          gender: f.get('gender') || null,
          birth_date: f.get('birth_date') || null,
          qualification: f.get('qualification') || null,
          license_number: f.get('license_number') || null,
          license_expiry: f.get('license_expiry') || null,
          joining_date: f.get('joining_date') || null,
        };
        const msg = $('#edit-msg'); msg.textContent = ''; msg.className = 'msg';
        try {
          await api(`/api/staff/${s.id}`, { method: 'PUT', body: JSON.stringify(body) });
          closeModal();
          renderStaff(root);
        } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
      });
    }));

    document.querySelectorAll('[data-deactivate]').forEach((b) => b.addEventListener('click', async () => {
      const s = staff.find((x) => String(x.id) === b.dataset.deactivate);
      if (!confirm(`Deactivate ${s.full_name}? Their attendance and leave history is kept.`)) return;
      try {
        await api(`/api/staff/${s.id}`, { method: 'DELETE' });
        renderStaff(root);
      } catch (e) { alert(e.message); }
    }));

    document.querySelectorAll('[data-activate]').forEach((b) => b.addEventListener('click', async () => {
      try {
        await api(`/api/staff/${b.dataset.activate}`, {
          method: 'PUT',
          body: JSON.stringify({ is_active: true }),
        });
        renderStaff(root);
      } catch (e) { alert(e.message); }
    }));
  } catch (e) {
    root.innerHTML = `<p class="error">${e.message}</p>`;
  }
}

// ---------- Attendance ----------
async function renderAttendance(root) {
  const today = new Date().toISOString().slice(0, 10);
  root.innerHTML = `
    <h2 class="page-title">Attendance</h2>
    <div class="card">
      <div class="toolbar">
        <label>Grade<select id="att-grade">${gradeOptions('grade_5')}</select></label>
        <label>Section<input id="att-section" placeholder="A" value="A" /></label>
        <label>Date<input id="att-date" type="date" value="${today}" /></label>
        <button class="btn" id="att-load">Load class</button>
      </div>
      <div id="att-list" class="msg"></div>
    </div>
    <div class="card hidden" id="att-mark-card">
      <h3>Mark attendance</h3>
      <p class="muted">Everyone is Present by default — change only the students who are absent, late or excused.</p>
      <table>
        <thead><tr><th>Student</th><th>Status</th></tr></thead>
        <tbody id="att-tbody"></tbody>
      </table>
      <div style="margin-top:14px"><button class="btn" id="att-save">Save attendance</button></div>
      <div id="att-msg" class="msg"></div>
    </div>`;

  const load = async () => {
    const grade = $('#att-grade').value;
    const section = $('#att-section').value.trim() || null;
    const date = $('#att-date').value;
    const listDiv = $('#att-list');
    listDiv.textContent = 'Loading…';
    try {
      const students = await api(`/api/students/`);
      const cls = students.filter((s) =>
        s.grade_level === grade && (section ? s.section === section : !s.section)
      );
      if (!cls.length) { listDiv.textContent = 'No students in this class'; hide($('#att-mark-card')); return; }
      let existing = { entries: [] };
      try {
        existing = await api(`/api/attendance/class?date=${date}&grade_level=${grade}` + (section ? `&section=${encodeURIComponent(section)}` : ''));
      } catch (_) {}
      const statusByStudent = {};
      (existing.entries || []).forEach((e) => { statusByStudent[e.student_id] = e.status; });

      $('#att-tbody').innerHTML = cls.map((s) => `
        <tr>
          <td>${s.full_name} <span class="muted">(${s.student_number})</span></td>
          <td>
            <select data-student="${s.id}">
              <option value="present"${(statusByStudent[s.id] || 'present') === 'present' ? ' selected' : ''}>Present</option>
              <option value="absent"${statusByStudent[s.id] === 'absent' ? ' selected' : ''}>Absent</option>
              <option value="late"${statusByStudent[s.id] === 'late' ? ' selected' : ''}>Late</option>
              <option value="excused"${statusByStudent[s.id] === 'excused' ? ' selected' : ''}>Excused</option>
            </select>
          </td>
        </tr>`).join('');
      show($('#att-mark-card'));
      listDiv.textContent = `Loaded ${cls.length} students`;
    } catch (e) {
      listDiv.textContent = e.message;
    }
  };

  $('#att-load').addEventListener('click', load);
  $('#att-save').addEventListener('click', async () => {
    const grade = $('#att-grade').value;
    const section = $('#att-section').value.trim() || null;
    const date = $('#att-date').value;
    const entries = [...document.querySelectorAll('#att-tbody select')].map((sel) => ({
      student_id: Number(sel.dataset.student),
      status: sel.value,
    }));
    const msg = $('#att-msg'); msg.textContent = ''; msg.className = 'msg';
    try {
      const qs = `grade_level=${encodeURIComponent(grade)}` + (section ? `&section=${encodeURIComponent(section)}` : '');
      await api(`/api/attendance/mark?${qs}`, { method: 'POST', body: JSON.stringify({ date, entries }) });
      msg.textContent = 'Attendance saved';
    } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
  });
}

// ---------- Reports ----------
async function renderReports(root) {
  const now = new Date();
  const y = now.getFullYear();
  const m = now.getMonth() + 1;
  root.innerHTML = `
    <h2 class="page-title">Monthly attendance report</h2>
    <div class="card">
      <div class="toolbar">
        <label>Grade<select id="rep-grade">${gradeOptions('grade_5')}</select></label>
        <label>Section<input id="rep-section" placeholder="A" value="A" /></label>
        <label>Year<input id="rep-year" type="number" value="${y}" /></label>
        <label>Month<input id="rep-month" type="number" min="1" max="12" value="${m}" /></label>
        <button class="btn" id="rep-load">Load report</button>
      </div>
      <div id="rep-out"></div>
    </div>`;

  $('#rep-load').addEventListener('click', async () => {
    const grade = $('#rep-grade').value;
    const section = $('#rep-section').value.trim() || null;
    const year = $('#rep-year').value;
    const month = $('#rep-month').value;
    const out = $('#rep-out');
    out.innerHTML = '<p class="muted">Loading…</p>';
    try {
      const qs = `grade_level=${encodeURIComponent(grade)}&year=${year}&month=${month}` + (section ? `&section=${encodeURIComponent(section)}` : '');
      const data = await api(`/api/attendance/report/class?${qs}`);
      if (!data.items || !data.items.length) {
        out.innerHTML = '<p class="muted">No attendance recorded for this class in this month.</p>';
        return;
      }
      out.innerHTML = `
        <table>
          <thead><tr><th>Student</th><th>Present</th><th>Absent</th><th>Late</th><th>Excused</th><th>Total marked</th><th>Attendance rate</th></tr></thead>
          <tbody>
            ${data.items.map((i) => `
              <tr>
                <td>${i.full_name}</td>
                <td>${i.present}</td><td>${i.absent}</td><td>${i.late}</td><td>${i.excused}</td>
                <td>${i.total_marked}</td>
                <td><strong>${i.attendance_rate}%</strong></td>
              </tr>`).join('')}
          </tbody>
        </table>`;
    } catch (e) {
      out.innerHTML = `<p class="error">${e.message}</p>`;
    }
  });
}



// ---------- Homework ----------
async function renderHomework(root) {
  try {
    const items = await api('/api/homework/');
    root.innerHTML = `
      <h2 class="page-title">Homework</h2>
      <div class="card">
        <h3>Add homework</h3>
        <form id="hw-form">
          <div class="form-row">
            <label>Grade<select name="grade_level" required>${gradeOptions('grade_5')}</select></label>
            <label>Section<input name="section" placeholder="A" /></label>
            <label>Subject<input name="subject" required /></label>
            <label>Due date<input name="due_date" type="date" /></label>
            <label>Academic year<input name="academic_year" placeholder="2026/2027" required /></label>
          </div>
          <div class="form-row" style="margin-top:10px">
            <label style="grid-column: 1 / -1">Description<textarea name="description" rows="2" required></textarea></label>
          </div>
          <div style="margin-top:14px"><button class="btn" type="submit">Create homework</button></div>
          <div id="hw-msg" class="msg"></div>
        </form>
      </div>
      <div class="card">
        <h3>All homework (${items.length})</h3>
        <table>
          <thead><tr><th>#</th><th>Grade</th><th>Section</th><th>Subject</th><th>Description</th><th>Due</th><th>Academic year</th><th>Actions</th></tr></thead>
          <tbody>
            ${items.map((h) => `
              <tr>
                <td>${h.id}</td>
                <td>${(GRADES.find(([v]) => v === h.grade_level) || [h.grade_level, h.grade_level])[1]}</td>
                <td>${h.section || '—'}</td>
                <td>${h.subject}</td>
                <td>${h.description}</td>
                <td>${h.due_date || '—'}</td>
                <td>${h.academic_year}</td>
                <td>
                  <button class="btn small" data-edit="${h.id}">Edit</button>
                  <button class="btn danger small" data-del="${h.id}">Delete</button>
                </td>
              </tr>`).join('')
              || '<tr><td colspan="8" class="muted">No homework yet</td></tr>'}
          </tbody>
        </table>
      </div>`;

    $('#hw-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const f = new FormData(ev.target);
      const body = {
        grade_level: f.get('grade_level'),
        section: f.get('section') || null,
        subject: f.get('subject'),
        description: f.get('description'),
        due_date: f.get('due_date') || null,
        academic_year: f.get('academic_year'),
      };
      const msg = $('#hw-msg'); msg.textContent = ''; msg.className = 'msg';
      try {
        await api('/api/homework/', { method: 'POST', body: JSON.stringify(body) });
        msg.textContent = 'Homework created';
        renderHomework(root);
      } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
    });

    document.querySelectorAll('[data-edit]').forEach((b) => b.addEventListener('click', () => {
      const h = items.find((x) => String(x.id) === b.dataset.edit);
      openModal(`
        <h3>Edit homework</h3>
        <form id="edit-hw-form">
          <div class="form-row">
            <label>Grade<select name="grade_level" required>${gradeOptions(h.grade_level)}</select></label>
            <label>Section<input name="section" value="${h.section || ''}" /></label>
            <label>Subject<input name="subject" value="${h.subject}" required /></label>
            <label>Due date<input name="due_date" type="date" value="${h.due_date || ''}" /></label>
            <label>Academic year<input name="academic_year" value="${h.academic_year}" required /></label>
          </div>
          <div class="form-row" style="margin-top:10px">
            <label style="grid-column: 1 / -1">Description<textarea name="description" rows="2" required>${h.description}</textarea></label>
          </div>
          <div class="modal-actions">
            <button type="button" class="btn secondary" id="edit-hw-cancel">Cancel</button>
            <button type="submit" class="btn">Save changes</button>
          </div>
          <div id="edit-hw-msg" class="msg"></div>
        </form>`);
      $('#edit-hw-cancel').addEventListener('click', closeModal);
      $('#edit-hw-form').addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const f = new FormData(ev.target);
        const body = {
          grade_level: f.get('grade_level'),
          section: f.get('section') || null,
          subject: f.get('subject'),
          description: f.get('description'),
          due_date: f.get('due_date') || null,
          academic_year: f.get('academic_year'),
        };
        const msg = $('#edit-hw-msg'); msg.textContent = ''; msg.className = 'msg';
        try {
          await api(`/api/homework/${h.id}`, { method: 'PUT', body: JSON.stringify(body) });
          closeModal();
          renderHomework(root);
        } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
      });
    }));

    document.querySelectorAll('[data-del]').forEach((b) => b.addEventListener('click', async () => {
      const h = items.find((x) => String(x.id) === b.dataset.del);
      if (!confirm(`Delete the "${h.subject}" homework for ${h.grade_level}${h.section ? ' ' + h.section : ''}?`)) return;
      try {
        await api(`/api/homework/${h.id}`, { method: 'DELETE' });
        renderHomework(root);
      } catch (e) { alert(e.message); }
    }));
  } catch (e) {
    root.innerHTML = `<p class="error">${e.message}</p>`;
  }
}

// ---------- Topics ----------
async function renderTopics(root) {
  try {
    const topics = await api('/api/topics/');
    root.innerHTML = `
      <h2 class="page-title">Topics</h2>
      <div class="card">
        <h3>Add topic</h3>
        <form id="topic-form">
          <div class="form-row">
            <label>Name<input name="name" required /></label>
            <label>Path<input name="path" placeholder="Math/Arithmetic/Fractions" required /></label>
            <label>Parent topic
              <select name="parent_topic_id">
                <option value="">— none —</option>
                ${topics.map((t) => `<option value="${t.id}">${t.name}</option>`).join('')}
              </select>
            </label>
          </div>
          <div style="margin-top:14px"><button class="btn" type="submit">Create topic</button></div>
          <div id="topic-msg" class="msg"></div>
        </form>
      </div>
      <div class="card">
        <h3>All topics (${topics.length})</h3>
        <table>
          <thead><tr><th>#</th><th>Name</th><th>Path</th><th></th></tr></thead>
          <tbody>
            ${topics.map((t) => `<tr><td>${t.id}</td><td>${t.name}</td><td>${t.path || '—'}</td>
              <td>
                <button class="btn small" data-tedit="${t.id}">Edit</button>
                <button class="btn danger small" data-tdel="${t.id}">Delete</button>
              </td></tr>`).join('')
              || '<tr><td colspan="4" class="muted">No topics yet</td></tr>'}
          </tbody>
        </table>
      </div>`;

    $('#topic-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const f = new FormData(ev.target);
      const body = {
        name: f.get('name'),
        path: f.get('path'),
        parent_topic_id: f.get('parent_topic_id') ? Number(f.get('parent_topic_id')) : null,
      };
      const msg = $('#topic-msg'); msg.textContent = ''; msg.className = 'msg';
      try {
                await api('/api/topics/', { method: 'POST', body: JSON.stringify(body) });
        msg.textContent = 'Topic created';
        renderTopics(root);
      } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
    });

    document.querySelectorAll('[data-tedit]').forEach((b) => b.addEventListener('click', () => {
      const t = topics.find((x) => String(x.id) === b.dataset.tedit);
      openModal(`
        <h3>Edit topic</h3>
        <form id="edit-topic-form">
          <div class="form-row">
            <label>Name<input name="name" value="${t.name}" required /></label>
            <label>Path<input name="path" value="${t.path || ''}" /></label>
            <label>Parent topic
              <select name="parent_topic_id">
                <option value="">— none —</option>
                ${topics.filter((x) => x.id !== t.id).map((x) => `<option value="${x.id}"${x.id === t.parent_topic_id ? ' selected' : ''}>${x.name}</option>`).join('')}
              </select>
            </label>
          </div>
          <div class="modal-actions">
            <button type="button" class="btn secondary" id="edit-cancel">Cancel</button>
            <button type="submit" class="btn">Save changes</button>
          </div>
          <div id="edit-msg" class="msg"></div>
        </form>`);
      $('#edit-cancel').addEventListener('click', closeModal);
      $('#edit-topic-form').addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const f = new FormData(ev.target);
        const msg = $('#edit-msg'); msg.textContent = ''; msg.className = 'msg';
        try {
          await api(`/api/topics/${t.id}`, {
            method: 'PUT',
            body: JSON.stringify({
              name: f.get('name'),
              path: f.get('path') || null,
              parent_topic_id: f.get('parent_topic_id') ? Number(f.get('parent_topic_id')) : null,
            }),
          });
          closeModal();
          renderTopics(root);
        } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
      });
    }));

    document.querySelectorAll('[data-tdel]').forEach((b) => b.addEventListener('click', async () => {
      const t = topics.find((x) => String(x.id) === b.dataset.tdel);
      if (!confirm(`Delete topic "${t.name}"?`)) return;
      try {
        await api(`/api/topics/${t.id}`, { method: 'DELETE' });
        renderTopics(root);
      } catch (e) { alert(e.message); }
    }));
  } catch (e) {
    root.innerHTML = `<p class="error">${e.message}</p>`;
  }
}

// ---------- Exams list ----------
async function renderExams(root) {
  editingQuestion = null;
  try {
    const exams = await api('/api/exams/');
    root.innerHTML = `
      <h2 class="page-title">Exams</h2>
      <div class="card">
        <h3>Add exam</h3>
        <form id="exam-form">
          <div class="form-row">
            <label>Grade<select name="grade_level" required>${gradeOptions('grade_5')}</select></label>
            <label>Subject<input name="subject" required /></label>
            <label>Term<input name="term" placeholder="Term 1" required /></label>
            <label>Academic year<input name="academic_year" placeholder="2026/2027" required /></label>
            <label>Date<input name="date" type="date" required /></label>
          </div>
          <div style="margin-top:14px"><button class="btn" type="submit">Create exam</button></div>
          <div id="exam-msg" class="msg"></div>
        </form>
      </div>
      <div class="card">
        <h3>All exams (${exams.length})</h3>
        <table>
          <thead><tr><th>#</th><th>Grade</th><th>Section</th><th>Subject</th><th>Term</th><th>Year</th><th>Date</th><th>Total</th><th></th></tr></thead>
          <tbody>
            ${exams.map((e) => `
              <tr>
                <td>${e.id}</td>
                <td>${(GRADES.find(([v]) => v === e.grade_level) || [e.grade_level, e.grade_level])[1]}</td>
                <td>${e.section || '—'}</td><td>${e.subject}</td><td>${e.term}</td>
                <td>${e.academic_year}</td><td>${(e.date || '').slice(0,10)}</td>
                <td>${e.total_marks}</td>
                <td>
                  <a class="small-link" href="#/exams/${e.id}">Open</a>
                  &nbsp;<a class="small-link" href="#/exams/${e.id}/scores">Scores</a>
                  &nbsp;<a class="small-link" href="#/exams/${e.id}/results">Results</a>
                  &nbsp;<a class="small-link" href="#/exams/${e.id}/diagnostic">Diagnostic</a>
                </td>
              </tr>`).join('') || '<tr><td colspan="9" class="muted">No exams yet</td></tr>'}
          </tbody>
        </table>
      </div>`;

    $('#exam-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const f = new FormData(ev.target);
      const body = {
        grade_level: f.get('grade_level'),
        subject: f.get('subject'),
        term: f.get('term'),
        academic_year: f.get('academic_year'),
        date: f.get('date'),
      };
      const msg = $('#exam-msg'); msg.textContent = ''; msg.className = 'msg';
      try {
        await api('/api/exams/', { method: 'POST', body: JSON.stringify(body) });
        msg.textContent = 'Exam created';
        renderExams(root);
      } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
    });
  } catch (e) {
    root.innerHTML = `<p class="error">${e.message}</p>`;
  }
}

// ---------- Exam detail (questions + editor) ----------
function questionFieldsHTML(type, q = {}) {
  const opts = q.options || [{key: 'A', text: ''}, {key: 'B', text: ''}];
  const pairs = q.matching_pairs || [{left: '', right: ''}, {left: '', right: ''}];
  if (type === 'multiple_choice') {
    return `
      <div class="form-type-fields" data-fields="multiple_choice">
        <label>Options</label>
        <div id="opt-list">
          ${opts.map((o) => `
            <div class="option-row">
              <input class="opt-key" value="${o.key}" placeholder="A" />
              <input class="opt-text" value="${o.text || ''}" placeholder="option text" />
              <button type="button" class="btn secondary small remove-opt">×</button>
            </div>`).join('')}
        </div>
        <button type="button" class="btn secondary small" id="add-opt">+ Add option</button>
        <label style="display:block;margin-top:10px">Correct answer key
          <input id="correct-answer" value="${q.correct_answer || ''}" placeholder="A" />
        </label>
      </div>`;
  }
  if (type === 'true_false') {
    return `
      <div class="form-type-fields" data-fields="true_false">
        <label>Correct answer
          <select id="correct-answer">
            <option value="true"${q.correct_answer === 'true' ? ' selected' : ''}>True</option>
            <option value="false"${q.correct_answer === 'false' ? ' selected' : ''}>False</option>
          </select>
        </label>
      </div>`;
  }
  if (type === 'matching') {
    return `
      <div class="form-type-fields" data-fields="matching">
        <label>Matching pairs</label>
        <div id="pair-list">
          ${pairs.map((p) => `
            <div class="pair-row">
              <input class="pair-left" value="${p.left || ''}" placeholder="left" />
              <input class="pair-right" value="${p.right || ''}" placeholder="right" />
              <button type="button" class="btn secondary small remove-pair">×</button>
            </div>`).join('')}
        </div>
        <button type="button" class="btn secondary small" id="add-pair">+ Add pair</button>
      </div>`;
  }
  if (type === 'explain') {
    return `
      <div class="form-type-fields" data-fields="explain">
        <label>Marking guide (the "correct answer" shown on the report)
          <textarea id="marking-guide" rows="3">${q.marking_guide || ''}</textarea>
        </label>
      </div>`;
  }
  return '';
}

function parsePastedQuestions(text, startOrder) {
  const lines = String(text || '').replace(/\r/g, '').split('\n');
  const chunks = [];
  let cur = null;
  let last = 'text';
  const close = () => { if (cur) chunks.push(cur); cur = null; };

  for (const raw of lines) {
    const line = raw.trim();
    if (!line) continue;

    let m = line.match(/^(\d+)\s*[.)]\s*(.+)$/);
    if (m) {
      close();
      cur = { text: m[2].trim(), options: [], pairs: [], answer: '', marks: null };
      last = 'text';
      continue;
    }
    if (!cur) continue;

    m = line.match(/^([A-Za-z])\s*[.)]\s*(.+)$/);
    if (m) {
      cur.options.push({ key: m[1].toUpperCase(), text: m[2].trim() });
      last = 'opt';
      continue;
    }

    m = line.match(/^match\s*[:\-]\s*(.+?)\s*=\s*(.+)$/i);
    if (m) {
      cur.pairs.push({ left: m[1].trim(), right: m[2].trim() });
      last = 'pair';
      continue;
    }

    m = line.match(/^(?:correct\s+)?(?:answer|ans)\s*[:\-–]\s*(.*)$/i);
    if (m) { cur.answer = m[1].trim(); last = 'answer'; continue; }

    m = line.match(/^(?:marks?|points?|pts?)\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*$/i);
    if (m) { cur.marks = Number(m[1]); continue; }

    if (last === 'opt' && cur.options.length) cur.options[cur.options.length - 1].text += ' ' + line;
    else if (last === 'pair' && cur.pairs.length) cur.pairs[cur.pairs.length - 1].right += ' ' + line;
    else if (last === 'answer') cur.answer += ' ' + line;
    else cur.text += ' ' + line;
  }
  close();

  const questions = [];
  const problems = [];

  chunks.forEach((q, i) => {
    const order = startOrder + i;
    const im = q.text.match(/[\(\[]\s*(\d+(?:\.\d+)?)\s*(?:marks?|points?|pts?)\s*[\)\]]\s*$/i);
    if (im) { q.marks = q.marks || Number(im[1]); q.text = q.text.replace(im[0], '').trim(); }

    const marks = q.marks || 1;
    const answer = (q.answer || '').trim();

    if (q.options.length >= 2) {
      let key = answer;
      const byText = q.options.find((o) => o.text.toLowerCase() === answer.toLowerCase());
      if (byText) key = byText.key;
      const valid = q.options.find((o) => o.key.toLowerCase() === key.toLowerCase());
      if (!valid) problems.push(`Question ${order}: answer "${answer}" doesn't match any option`);
      questions.push({
        order, marks, type: 'multiple_choice', text: q.text.trim(),
        options: q.options,
        correct_answer: valid ? valid.key : answer.toUpperCase(),
      });
    } else if (q.pairs.length >= 2) {
      questions.push({ order, marks, type: 'matching', text: q.text.trim(), matching_pairs: q.pairs });
    } else if (/^(true|false|t|f)$/i.test(answer)) {
      questions.push({
        order, marks, type: 'true_false', text: q.text.trim(),
        correct_answer: /^t/i.test(answer) ? 'true' : 'false',
      });
    } else if (answer) {
      questions.push({
        order, marks, type: 'explain', text: q.text.trim(),
        marking_guide: answer,
      });
    } else {
      problems.push(`Question ${order}: no "Answer:" line — added as essay with no marking guide`);
      questions.push({ order, marks, type: 'explain', text: q.text.trim() });
    }
  });

  return { questions, problems };
}

async function renderExamDetail(root, examId) {
  try {
    const [exams, questions] = await Promise.all([
      api(`/api/exams/`),
      api(`/api/exams/${examId}/questions`),
    ]);
    const topics = [];
    const exam = exams.find((e) => String(e.id) === String(examId));
    if (!exam) { root.innerHTML = '<p class="error">Exam not found</p>'; return; }

    let editing = editingQuestion;

    function formHTML() {
      const q = editing || {};
      const t = q.type || 'multiple_choice';
      return `
        <form id="q-form">
          <div class="form-row">
            <label>Order<input name="order" type="number" value="${q.order || (questions.length + 1)}" required /></label>
            <label>Type
              <select name="type" id="q-type" ${editing ? 'disabled' : ''}>
                ${QUESTION_TYPES.map(([v, l]) => `<option value="${v}"${v === t ? ' selected' : ''}>${l}</option>`).join('')}
              </select>
            </label>
            <label>Marks<input name="marks" type="number" step="0.5" value="${q.marks || 1}" required /></label>
            topic_id: f.get('topic_id') ? Number(f.get('topic_id')) : null,
          </div>
          <div class="form-row" style="margin-top:10px">
            <label style="grid-column: 1 / -1">Question text<textarea name="text" rows="2" required>${q.text || ''}</textarea></label>
          </div>
          <div id="type-fields">${questionFieldsHTML(t, q)}</div>
          <div style="margin-top:14px">
            <button class="btn" type="submit">${editing ? 'Save changes' : 'Add question'}</button>
            ${editing ? `<button type="button" class="btn secondary" id="cancel-edit">Cancel</button>` : ''}
          </div>
          <div id="q-msg" class="msg"></div>
        </form>`;
    }

    function wireForm() {
      const typeSel = $('#q-type');
      if (typeSel) {
        typeSel.addEventListener('change', () => {
          $('#type-fields').innerHTML = questionFieldsHTML(typeSel.value, editing || {});
          wireForm();
        });
      }
      const addOpt = $('#add-opt');
      if (addOpt) addOpt.addEventListener('click', () => {
        const row = document.createElement('div');
        row.className = 'option-row';
        row.innerHTML = `<input class="opt-key" placeholder="A" /><input class="opt-text" placeholder="option text" /><button type="button" class="btn secondary small remove-opt">×</button>`;
        $('#opt-list').appendChild(row);
      });
      document.querySelectorAll('.remove-opt').forEach((b) => b.addEventListener('click', (e) => {
        if ($('#opt-list').children.length > 2) e.target.closest('.option-row').remove();
      }));
      const addPair = $('#add-pair');
      if (addPair) addPair.addEventListener('click', () => {
        const row = document.createElement('div');
        row.className = 'pair-row';
        row.innerHTML = `<input class="pair-left" placeholder="left" /><input class="pair-right" placeholder="right" /><button type="button" class="btn secondary small remove-pair">×</button>`;
        $('#pair-list').appendChild(row);
      });
      document.querySelectorAll('.remove-pair').forEach((b) => b.addEventListener('click', (e) => {
        if ($('#pair-list').children.length > 2) e.target.closest('.pair-row').remove();
      }));

      $('#q-form').addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const f = new FormData(ev.target);
        const type = editing ? editing.type : f.get('type');
        const body = {
          order: Number(f.get('order')),
          text: f.get('text'),
          topic_id: f.get('topic_id') ? Number(f.get('topic_id')) : null,
          marks: Number(f.get('marks')),
        };
        if (!editing) body.type = type;

        if (type === 'multiple_choice') {
          const keys = [...document.querySelectorAll('.opt-key')].map((i) => i.value.trim());
          const texts = [...document.querySelectorAll('.opt-text')].map((i) => i.value.trim());
          body.options = keys.map((k, i) => ({ key: k, text: texts[i] || '' }));
          body.correct_answer = ($('#correct-answer') || {}).value?.trim() || '';
        } else if (type === 'true_false') {
          body.correct_answer = ($('#correct-answer') || {}).value;
        } else if (type === 'matching') {
          const lefts = [...document.querySelectorAll('.pair-left')].map((i) => i.value.trim());
          const rights = [...document.querySelectorAll('.pair-right')].map((i) => i.value.trim());
          body.matching_pairs = lefts.map((l, i) => ({ left: l, right: rights[i] || '' }));
        } else if (type === 'explain') {
          body.marking_guide = ($('#marking-guide') || {}).value || '';
        }

        const msg = $('#q-msg'); msg.textContent = ''; msg.className = 'msg';
        try {
          if (editing) {
            await api(`/api/exams/${examId}/questions/${editing.id}`, { method: 'PUT', body: JSON.stringify(body) });
          } else {
            await api(`/api/exams/${examId}/questions`, { method: 'POST', body: JSON.stringify([body]) });
          }
          editingQuestion = null;
          renderExamDetail(root, examId);
        } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
      });

      const cancel = $('#cancel-edit');
      if (cancel) cancel.addEventListener('click', () => { editingQuestion = null; renderExamDetail(root, examId); });
    }

    root.innerHTML = `
        <div class="toolbar" style="margin-bottom:12px">
        <a class="small-link" href="#/exams">← All exams</a>
        ${(currentUser && currentUser.role === 'admin') ? `<button type="button" class="btn danger small" id="exam-delete" style="margin-left:auto">Delete exam</button>` : ''}
      </div>
      <h2 class="page-title">${exam.subject} — ${exam.term} (${exam.academic_year})</h2>
      <p class="muted">Grade ${(GRADES.find(([v]) => v === exam.grade_level) || [exam.grade_level, exam.grade_level])[1]}${exam.section ? ' · Section ' + exam.section : ''} · ${exam.date ? exam.date.slice(0,10) : ''} · Total ${exam.total_marks} marks</p>
      <p class="muted">Exam ID: <strong id="exam-id-value">${exam.id}</strong>
        <button type="button" class="btn secondary small" id="exam-id-copy">Copy ID</button>
      </p>

      <div class="card">
        <h3>Paste questions</h3>
        <p class="muted">Copy the questions from Word and paste here. Number each question (1. …). Options as A) … B) …, then a line "Answer: B". For true/false write "Answer: True". For an essay, the "Answer:" text becomes the marking guide. Marks: "(2 marks)" at the end of the question, or a line "Marks: 2" (default 1).</p>
        <textarea id="paste-text" rows="10" placeholder="1. What is 1/2 + 1/4?&#10;A) 1/4&#10;B) 3/4&#10;C) 1&#10;Answer: B&#10;(2 marks)&#10;&#10;2. A half is bigger than a quarter.&#10;Answer: True"></textarea>
        <div class="toolbar" style="margin-top:10px">
          <button class="btn" id="paste-add">Add questions</button>
        </div>
        <div id="paste-msg" class="msg"></div>
      </div>

      <div class="card">
        <h3>${editing ? 'Edit question' : 'Add question'}</h3>
        <div id="q-form-wrap">${formHTML()}</div>
      </div>

      <div class="card">
        <h3>Questions (${questions.length})</h3>
                <div id="q-list">
          ${questions.map((q) => `
            <div class="question-card">
              <div class="q-head">
                <div><strong>Q${q.order}.</strong> <span class="type-badge type-${q.type}">${q.type.replace('_', ' ')}</span> · ${q.marks} marks</div>
                <div class="q-actions">
                  <button class="btn secondary small" data-qimg="${q.id}">Upload image</button>
                  <button class="btn small" data-edit="${q.id}">Edit</button>
                  <button class="btn secondary small" data-del="${q.id}">Delete</button>
                </div>
              </div>
              <div>${q.text}</div>
              ${q.image_url ? `<img src="${q.image_url}" alt="" style="max-width:100%;max-height:260px;margin-top:8px;border-radius:8px" />` : ''}
              <input type="file" accept="image/png,image/jpeg" class="q-img-file" data-qimgfile="${q.id}" style="display:none" />
            </div>`).join('') || '<p class="muted">No questions yet</p>'}
        </div>
      </div>`;

    wireForm();

    if ($('#exam-delete')) {
      $('#exam-delete').addEventListener('click', async () => {
        if (!confirm(`Delete this exam (${exam.subject} — ${exam.term}) permanently?\n\nAll its questions, scores and results will be deleted.`)) return;
        try {
          await api(`/api/exams/${examId}`, { method: 'DELETE' });
          location.hash = '#/exams';
        } catch (e) { alert(e.message); }
      });
    }

    $('#exam-id-copy').addEventListener('click', async () => {
      const id = String(exam.id);
      try {
        await navigator.clipboard.writeText(id);
        alert('Exam ID copied: ' + id);
      } catch (_) {
        prompt('Copy the exam ID:', id);
      }
    });

    $('#paste-add').addEventListener('click', async () => {
      const msg = $('#paste-msg'); msg.textContent = ''; msg.className = 'msg';
      const startOrder = questions.length ? Math.max(...questions.map((q) => q.order)) + 1 : 1;
      const { questions: parsed, problems } = parsePastedQuestions($('#paste-text').value, startOrder);
      if (!parsed.length) {
        msg.textContent = 'Nothing recognised — number each question like "1. …"';
        msg.className = 'msg err';
        return;
      }
      try {
        await api(`/api/exams/${examId}/questions`, { method: 'POST', body: JSON.stringify(parsed) });
        alert(`Added ${parsed.length} question(s)` + (problems.length ? `\n\n${problems.join('\n')}` : ''));
        renderExamDetail(root, examId);
      } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
    });

    document.querySelectorAll('[data-edit]').forEach((b) => b.addEventListener('click', () => {
      editingQuestion = questions.find((q) => String(q.id) === b.dataset.edit) || null;
      renderExamDetail(root, examId);
    }));
    
  } catch (e) {
    root.innerHTML = `<p class="error">${e.message}</p>`;
  }
}

// ---------- Scores ----------
async function renderScores(root, examId) {
  try {
    const [exams, questions, students] = await Promise.all([
      api(`/api/exams/`),
      api(`/api/exams/${examId}/questions`),
      api('/api/students/'),
    ]);
    const exam = exams.find((e) => String(e.id) === String(examId));
    if (!exam) { root.innerHTML = '<p class="error">Exam not found</p>'; return; }

      const clsStudents = students.filter((s) => s.grade_level === exam.grade_level);

    root.innerHTML = `
      <div class="toolbar" style="margin-bottom:12px"><a class="small-link" href="#/exams">← All exams</a></div>
      <h2 class="page-title">Enter scores — ${exam.subject} ${exam.term}</h2>
      <p class="muted">Tick the questions each student got wrong. Everything unticked = full marks.</p>
      <div class="card">
        ${clsStudents.map((s) => `
          <div class="question-card" data-student="${s.id}">
            <div class="q-head"><div><strong>${s.full_name}</strong> <span class="muted">(${s.student_number})</span></div></div>
            ${questions.map((q) => `
              <label style="display:block;font-size:13px;margin-bottom:4px">
                <input type="checkbox" class="wrong-box" data-student="${s.id}" data-question="${q.id}" />
                Q${q.order} (${q.marks} marks) — ${q.text.slice(0, 60)}${q.text.length > 60 ? '…' : ''}
              </label>`).join('')}
          </div>`).join('') || '<p class="muted">No students in this class</p>'}
        <div style="margin-top:14px"><button class="btn" id="save-scores">Save all scores</button></div>
        <div id="scores-msg" class="msg"></div>
      </div>`;

    $('#save-scores').addEventListener('click', async () => {
      const byStudent = {};
      clsStudents.forEach((s) => { byStudent[s.id] = []; });
      document.querySelectorAll('.wrong-box:checked').forEach((cb) => {
        byStudent[Number(cb.dataset.student)].push({ question_id: Number(cb.dataset.question) });
      });
      const body = {
        students: clsStudents.map((s) => ({ student_id: s.id, wrong_questions: byStudent[s.id] })),
      };
      const msg = $('#scores-msg'); msg.textContent = ''; msg.className = 'msg';
      try {
        const r = await api(`/api/exams/${examId}/scores`, { method: 'POST', body: JSON.stringify(body) });
        msg.textContent = `Saved ${r.saved} scores for ${r.students} students`;
      } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
    });
  } catch (e) {
    root.innerHTML = `<p class="error">${e.message}</p>`;
  }
}

// ---------- Results ----------
async function renderResults(root, examId) {
  try {
    const [exams, results] = await Promise.all([
      api(`/api/exams/`),
      api(`/api/exams/${examId}/results`),
    ]);
    const exam = exams.find((e) => String(e.id) === String(examId));
    if (!exam) { root.innerHTML = '<p class="error">Exam not found</p>'; return; }

    root.innerHTML = `
      <div class="toolbar" style="margin-bottom:12px"><a class="small-link" href="#/exams">← All exams</a></div>
      <h2 class="page-title">Results — ${exam.subject} ${exam.term}</h2>
      <div class="card">
        <table>
          <thead><tr><th>Student</th><th>Obtained</th><th>Total</th><th>Percentage</th></tr></thead>
          <tbody>
            ${results.map((r) => `
              <tr>
                <td>${r.student_name}</td>
                <td>${r.obtained_marks}</td>
                <td>${r.total_marks}</td>
                <td><strong>${r.percentage}%</strong></td>
              </tr>`).join('') || '<tr><td colspan="4" class="muted">No results yet</td></tr>'}
          </tbody>
        </table>
      </div>`;
  } catch (e) {
    root.innerHTML = `<p class="error">${e.message}</p>`;
  }
}

// ---------- Diagnostic ----------
async function renderDiagnostic(root, examId) {
  try {
    const [exams, results] = await Promise.all([
      api(`/api/exams/`),
      api(`/api/exams/${examId}/results`),
    ]);
    const exam = exams.find((e) => String(e.id) === String(examId));
    if (!exam) { root.innerHTML = '<p class="error">Exam not found</p>'; return; }

    root.innerHTML = `
      <div class="toolbar" style="margin-bottom:12px"><a class="small-link" href="#/exams">← All exams</a></div>
      <h2 class="page-title">Diagnostic — ${exam.subject} ${exam.term}</h2>
      <div class="card">
        <div class="toolbar">
          <label>Student
            <select id="diag-student">
              ${results.map((r) => `<option value="${r.student_id}">${r.student_name}</option>`).join('')}
            </select>
          </label>
          <button class="btn" id="diag-load">Load diagnostic</button>
        </div>
        <div id="diag-out"></div>
      </div>`;

    $('#diag-load').addEventListener('click', async () => {
      const sid = $('#diag-student').value;
      const out = $('#diag-out');
      out.innerHTML = '<p class="muted">Loading…</p>';
      try {
        const d = await api(`/api/exams/${examId}/diagnostic/${sid}`);
        out.innerHTML = `
          <p><strong>${d.student_name}</strong> — ${d.obtained_marks} / ${d.total_marks} (${d.percentage}%)</p>
          <h4>Topic breakdown</h4>
          <table>
            <thead><tr><th>Topic</th><th>Questions</th><th>Correct</th><th>Marks</th><th>Lost</th></tr></thead>
            <tbody>
              ${d.topic_breakdown.map((t) => `
                <tr>
                  <td>${t.topic_name}</td>
                  <td>${t.total_questions}</td>
                  <td>${t.correct_questions}</td>
                  <td>${t.obtained_marks} / ${t.total_marks}</td>
                  <td><strong>${t.lost_marks}</strong></td>
                </tr>`).join('')}
            </tbody>
          </table>
          <h4 style="margin-top:14px">Missed questions</h4>
          ${d.missed_questions.length === 0 ? '<p class="muted">No missed questions</p>' :
            d.missed_questions.map((q) => `
              <div class="question-card">
                <strong>Q${q.order}.</strong> ${q.text}
                <div class="muted">${q.marks} marks · type: ${q.type}</div>
                ${q.correct_answer ? `<div><strong>Correct answer:</strong> ${q.correct_answer}</div>` : ''}
                ${q.matching_pairs ? `<div><strong>Matching pairs:</strong> ${q.matching_pairs.map((p) => `${p.left} → ${p.right}`).join(', ')}</div>` : ''}
                ${q.marking_guide ? `<div><strong>Marking guide:</strong> ${q.marking_guide}</div>` : ''}
                ${q.student_answer ? `<div><strong>Student answer:</strong> ${q.student_answer}</div>` : ''}
                ${q.teacher_note ? `<div><strong>Teacher note:</strong> ${q.teacher_note}</div>` : ''}
              </div>`).join('')}
          ${d.recommendation ? `<p><strong>Recommendation:</strong> ${d.recommendation}</p>` : ''}
        `;
      } catch (e) {
        out.innerHTML = `<p class="error">${e.message}</p>`;
      }
    });
  } catch (e) {
    root.innerHTML = `<p class="error">${e.message}</p>`;
  }
}

// ---------- Release (superadmin only) ----------
async function renderRelease(root) {
  root.innerHTML = `
    <h2 class="page-title">Diagnostic release</h2>
    <div class="card">
      <h3>Set release date</h3>
      <form id="rel-form">
        <div class="form-row">
          <label>Exam ID<input name="exam_id" type="number" required /></label>
          <label>Release date<input name="date" type="date" required /></label>
        </div>
        <div style="margin-top:14px"><button class="btn" type="submit">Set release date</button></div>
        <div id="rel-msg" class="msg"></div>
      </form>
    </div>`;

  $('#rel-form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const f = new FormData(ev.target);
    const msg = $('#rel-msg'); msg.textContent = ''; msg.className = 'msg';
    try {
      await api(`/api/exams/${f.get('exam_id')}/diagnostic-release`, {
        method: 'PATCH',
        body: JSON.stringify({ diagnostic_release_date: f.get('date') }),
      });
      msg.textContent = 'Release date set';
    } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
  });
}


// ---------- Users ----------
async function renderUsers(root) {
  try {
    const users = await api('/api/users/');
    const isSuper = currentUser && currentUser.role === 'super_admin';

    root.innerHTML = `
      <h2 class="page-title">Users</h2>
      <div class="card">
        <h3>Create user</h3>
        <form id="user-form">
          <div class="form-row">
            <label>Username<input name="username" required /></label>
            <label>Full name<input name="full_name" required /></label>
            <label>Password<input name="password" type="password" required /></label>
            <label>Role
              <select name="role">
                <option value="admin">Admin</option>
                <option value="teacher">Teacher</option>
                <option value="finance">Finance</option>
                <option value="parent">Parent</option>
              </select>
            </label>
            <label>Email<input name="email" type="email" /></label>
            <label>Phone<input name="phone" placeholder="0911234567" /></label>
            <label>Language
              <select name="language">
                <option value="en">English</option>
                <option value="am">Amharic</option>
              </select>
            </label>
            ${isSuper ? '<label>School ID<input name="school_id" type="number" required /></label>' : ''}
          </div>
          <div style="margin-top:14px"><button class="btn" type="submit">Create user</button></div>
          <div id="user-msg" class="msg"></div>
        </form>
      </div>
      <div class="card">
        <h3>All users (${users.length})</h3>
        <table>
          <thead><tr><th>#</th><th>Username</th><th>Name</th><th>Role</th><th>Active</th><th>Actions</th></tr></thead>
          <tbody>
            ${users.map((u) => `
              <tr>
                <td>${u.id}</td><td>${u.username}</td><td>${u.full_name}</td>
                <td>${u.role}</td><td>${u.is_active ? '✓' : '✗'}</td>
                <td>
                  <button class="btn small" data-edit="${u.id}">Edit</button>
                  ${u.is_active
                    ? `<button class="btn danger small" data-deactivate="${u.id}">Deactivate</button>`
                    : `<button class="btn small" data-activate="${u.id}">Activate</button>`}
                </td>
              </tr>`).join('') || '<tr><td colspan="6" class="muted">No users yet</td></tr>'}
          </tbody>
        </table>
      </div>`;

    $('#user-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const f = new FormData(ev.target);
      const body = {
        username: f.get('username'),
        full_name: f.get('full_name'),
        password: f.get('password'),
        role: f.get('role'),
        email: f.get('email') || null,
        phone: f.get('phone') || null,
        language: f.get('language') || 'en',
      };
      if (isSuper && f.get('school_id')) body.school_id = Number(f.get('school_id'));
      const msg = $('#user-msg'); msg.textContent = ''; msg.className = 'msg';
      try {
        await api('/api/users/', { method: 'POST', body: JSON.stringify(body) });
        msg.textContent = 'User created';
        renderUsers(root);
      } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
    });

    document.querySelectorAll('[data-edit]').forEach((b) => b.addEventListener('click', () => {
      const u = users.find((x) => String(x.id) === b.dataset.edit);
      openModal(`
        <h3>Edit user</h3>
        <form id="edit-user-form">
          <div class="form-row">
            <label>Full name<input name="full_name" value="${u.full_name}" required /></label>
            <label>Email<input name="email" type="email" value="${u.email || ''}" /></label>
            <label>Phone<input name="phone" value="${u.phone || ''}" /></label>
            <label>Role
              <select name="role">
                <option value="admin"${u.role === 'admin' ? ' selected' : ''}>Admin</option>
                <option value="teacher"${u.role === 'teacher' ? ' selected' : ''}>Teacher</option>
                <option value="finance"${u.role === 'finance' ? ' selected' : ''}>Finance</option>
                <option value="parent"${u.role === 'parent' ? ' selected' : ''}>Parent</option>
              </select>
            </label>
            <label>Language
              <select name="language">
                <option value="en"${u.language === 'en' ? ' selected' : ''}>English</option>
                <option value="am"${u.language === 'am' ? ' selected' : ''}>Amharic</option>
              </select>
            </label>
            <label>New password (optional)<input name="password" type="password" /></label>
          </div>
          <div class="modal-actions">
            <button type="button" class="btn secondary" id="edit-cancel">Cancel</button>
            <button type="submit" class="btn">Save changes</button>
          </div>
          <div id="edit-msg" class="msg"></div>
        </form>`);
      $('#edit-cancel').addEventListener('click', closeModal);
      $('#edit-user-form').addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const f = new FormData(ev.target);
        const body = {
          full_name: f.get('full_name'),
          email: f.get('email') || null,
          phone: f.get('phone') || null,
          role: f.get('role'),
          language: f.get('language'),
        };
        if (f.get('password')) body.password = f.get('password');
        const msg = $('#edit-msg'); msg.textContent = ''; msg.className = 'msg';
        try {
          await api(`/api/users/${u.id}`, { method: 'PUT', body: JSON.stringify(body) });
          closeModal();
          renderUsers(root);
        } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
      });
    }));

    document.querySelectorAll('[data-deactivate]').forEach((b) => b.addEventListener('click', async () => {
      const u = users.find((x) => String(x.id) === b.dataset.deactivate);
      if (!confirm(`Deactivate ${u.username}? They will no longer be able to log in. Their records stay.`)) return;
      try {
        await api(`/api/users/${u.id}`, { method: 'DELETE' });
        renderUsers(root);
      } catch (e) { alert(e.message); }
    }));

    document.querySelectorAll('[data-activate]').forEach((b) => b.addEventListener('click', async () => {
      try {
        await api(`/api/users/${b.dataset.activate}`, {
          method: 'PUT',
          body: JSON.stringify({ is_active: true }),
        });
        renderUsers(root);
      } catch (e) { alert(e.message); }
    }));
  } catch (e) {
    root.innerHTML = `<p class="error">${e.message}</p>`;
  }
}
     
// ---------- Schools (superadmin) ----------
async function renderSchools(root) {
  try {
    const schools = await api('/api/schools/');
    root.innerHTML = `
      <h2 class="page-title">Schools</h2>
      <div class="card">
        <h3>Create school</h3>
        <form id="school-form">
          <div class="form-row">
            <label>Name<input name="name" required /></label>
            <label>Address<input name="address" /></label>
            <label>Phone<input name="phone" /></label>
            <label>Email<input name="email" type="email" /></label>
            <label>Language
              <select name="language_default">
                <option value="en">English</option>
                <option value="am">Amharic</option>
              </select>
            </label>
          </div>
          <div style="margin-top:14px"><button class="btn" type="submit">Create school</button></div>
          <div id="school-msg" class="msg"></div>
        </form>
      </div>
      <div class="card">
        <h3>All schools (${schools.length})</h3>
        <table>
          <thead><tr><th>#</th><th>Name</th><th>Code</th><th>Phone</th><th>Active</th><th></th></tr></thead>
          <tbody>
            ${schools.map((s) => `
              <tr>
                <td>${s.id}</td><td>${s.name}</td><td><strong>${s.code}</strong></td>
                <td>${s.phone || '—'}</td><td>${s.is_active ? '✓' : '✗'}</td>
                <td><button class="btn small" data-edit-school="${s.id}">Edit</button></td>
              </tr>`).join('') || '<tr><td colspan="6" class="muted">No schools yet</td></tr>'}
          </tbody>
        </table>
      </div>`;

    $('#school-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const f = new FormData(ev.target);
      const msg = $('#school-msg'); msg.textContent = ''; msg.className = 'msg';
      try {
        const created = await api('/api/schools/', {
          method: 'POST',
          body: JSON.stringify({
            name: f.get('name'),
            address: f.get('address') || null,
            phone: f.get('phone') || null,
            email: f.get('email') || null,
            language_default: f.get('language_default') || 'en',
          }),
        });
                msg.textContent = `School created. Code: ${created.code}`;
        renderSchools(root);
      } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
    });

    document.querySelectorAll('[data-edit-school]').forEach((b) => b.addEventListener('click', () => {
      const s = schools.find((x) => String(x.id) === b.dataset.editSchool);
      openModal(`
        <h3>Edit school</h3>
        <form id="edit-school-form">
          <div class="form-row">
            <label>Name<input name="name" value="${s.name}" required /></label>
            <label>Address<input name="address" value="${s.address || ''}" /></label>
            <label>Phone<input name="phone" value="${s.phone || ''}" /></label>
            <label>Email<input name="email" type="email" value="${s.email || ''}" /></label>
          </div>
          <div class="muted" style="margin-top:8px">Code: <strong>${s.code}</strong> — fixed.</div>
          <div class="modal-actions">
            <button type="button" class="btn secondary" id="edit-cancel">Cancel</button>
            <button type="submit" class="btn">Save changes</button>
          </div>
          <div id="edit-msg" class="msg"></div>
        </form>`);
      $('#edit-cancel').addEventListener('click', closeModal);
      $('#edit-school-form').addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const f = new FormData(ev.target);
        const msg = $('#edit-msg'); msg.textContent = ''; msg.className = 'msg';
        try {
          await api(`/api/schools/${s.id}`, {
            method: 'PUT',
            body: JSON.stringify({
              name: f.get('name'),
              address: f.get('address') || null,
              phone: f.get('phone') || null,
              email: f.get('email') || null,
            }),
          });
          closeModal();
          renderSchools(root);
        } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
      });
    }));
  } catch (e) {
    root.innerHTML = `<p class="error">${e.message}</p>`;
  }
}

// ---------- Platform users (superadmin) ----------
async function renderPlatformUsers(root) {
  try {
    const schools = await api('/api/schools/');
    root.innerHTML = `
      <h2 class="page-title">Platform users</h2>
      <div class="card">
        <h3>Select school</h3>
        <div class="toolbar">
          <label>School
            <select id="pu-school">
              ${schools.map((s) => `<option value="${s.id}">#${s.id} — ${s.name} (${s.code})</option>`).join('')}
            </select>
          </label>
          <button class="btn" id="pu-load">Load users</button>
        </div>
      </div>
      <div class="card">
        <h3>Create user for the selected school</h3>
        <form id="pu-form">
          <div class="form-row">
            <label>Username<input name="username" required /></label>
            <label>Full name<input name="full_name" required /></label>
            <label>Password<input name="password" type="password" required /></label>
            <label>Role
              <select name="role">
                <option value="admin">Admin</option>
                <option value="teacher">Teacher</option>
                <option value="finance">Finance</option>
                <option value="parent">Parent</option>
              </select>
            </label>
            <label>Email<input name="email" type="email" /></label>
            <label>Phone<input name="phone" /></label>
          </div>
          <div style="margin-top:14px"><button class="btn" type="submit">Create user</button></div>
          <div id="pu-msg" class="msg"></div>
        </form>
      </div>
      <div class="card">
        <h3>Users in the selected school</h3>
        <div id="pu-list"></div>
      </div>`;

    const loadUsers = async () => {
      const schoolId = $('#pu-school').value;
      const listDiv = $('#pu-list');
      listDiv.innerHTML = '<p class="muted">Loading…</p>';
      try {
        const users = await api(`/api/users/by-school/${schoolId}`);
        listDiv.innerHTML = `
          <table>
            <thead><tr><th>#</th><th>Username</th><th>Name</th><th>Role</th><th>Active</th></tr></thead>
            <tbody>
              ${users.map((u) => `
                <tr>
                  <td>${u.id}</td><td>${u.username}</td><td>${u.full_name}</td>
                  <td>${u.role}</td><td>${u.is_active ? '✓' : '✗'}</td>
                </tr>`).join('') || '<tr><td colspan="5" class="muted">No users in this school</td></tr>'}
            </tbody>
          </table>`;
      } catch (e) {
        listDiv.innerHTML = `<p class="error">${e.message}</p>`;
      }
    };

    $('#pu-load').addEventListener('click', loadUsers);

    $('#pu-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const f = new FormData(ev.target);
      const schoolId = Number($('#pu-school').value);
      const msg = $('#pu-msg'); msg.textContent = ''; msg.className = 'msg';
      try {
        await api('/api/users/', {
          method: 'POST',
          body: JSON.stringify({
            school_id: schoolId,
            username: f.get('username'),
            full_name: f.get('full_name'),
            password: f.get('password'),
            role: f.get('role'),
            email: f.get('email') || null,
            phone: f.get('phone') || null,
            language: 'en',
          }),
        });
        msg.textContent = 'User created';
        loadUsers();
      } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
    });

    loadUsers();
  } catch (e) {
    root.innerHTML = `<p class="error">${e.message}</p>`;
  }
}

// ---------- Modal helper ----------
function openModal(html) {
  closeModal();
  const overlay = document.createElement('div');
  overlay.className = 'modal-overlay';
  overlay.id = 'admin-modal';
  overlay.innerHTML = `<div class="modal-card">${html}</div>`;
  overlay.addEventListener('click', (e) => {
    if (e.target === overlay) closeModal();
  });
  document.body.appendChild(overlay);
}

function closeModal() {
  const m = document.getElementById('admin-modal');
  if (m) m.remove();
}

// ---------- Comments ----------
 async function renderComments(root) {
  try {
    const students = await api('/api/students/');

    const order = GRADES.map(([v]) => v);
    const pairs = [];
    students.forEach((s) => {
      const sec = s.section || '';
      if (!pairs.some((p) => p.grade === s.grade_level && p.section === sec)) {
        pairs.push({ grade: s.grade_level, section: sec });
      }
    });
    const grades = [...new Set(pairs.map((p) => p.grade))]
      .sort((a, b) => order.indexOf(a) - order.indexOf(b));
    const gradeLabel = (g) => (GRADES.find(([v]) => v === g) || [g, g])[1];

    const fmtDate = (iso) => {
      if (!iso) return '';
      const d = new Date(iso);
      if (isNaN(d.getTime())) return '';
      const p = (n) => String(n).padStart(2, '0');
      return `${p(d.getDate())}/${p(d.getMonth() + 1)}/${String(d.getFullYear()).slice(-2)}`;
    };

    root.innerHTML = `
      <h2 class="page-title">Comments</h2>
      <div class="card">
        <div class="toolbar">
          <label>Grade<select id="cm-grade">${grades.map((g) => `<option value="${g}">${gradeLabel(g)}</option>`).join('')}</select></label>
          <label>Section<select id="cm-section"></select></label>
        </div>
        <div id="cm-class" style="margin-top:12px"></div>
      </div>
      <div class="card hidden" id="cm-student-card">
        <div class="toolbar" style="justify-content:space-between">
          <h3 id="cm-student-title" style="margin:0"></h3>
          <button type="button" class="btn secondary small" id="cm-close">← Back to class list</button>
        </div>
        <div id="cm-list"></div>
        <hr style="margin:16px 0" />
        <h4>Write a comment</h4>
        <form id="cm-form">
          <div class="form-row">
            <label style="grid-column: 1 / -1">Comment
              <textarea name="body" rows="3" required></textarea>
            </label>
            <label>Visible to
              <select name="visibility">
                <option value="both">Parents and admin</option>
                <option value="parents">Parents only</option>
                <option value="admin">Admin only</option>
              </select>
            </label>
          </div>
          <div style="margin-top:14px"><button class="btn" type="submit">Save comment</button></div>
          <div id="cm-msg" class="msg"></div>
        </form>
      </div>`;

    let currentStudent = null;

    const renderClass = () => {
      const grade = $('#cm-grade').value;
      const section = $('#cm-section').value;
      const cls = students.filter((s) => s.grade_level === grade && (s.section || '') === section);
      $('#cm-class').innerHTML = cls.length
        ? `<div class="toolbar">${cls.map((s) => `<button type="button" class="btn secondary small" data-pick="${s.id}">${s.full_name} (${s.student_number})</button>`).join('')}</div>`
        : '<p class="muted">No students in this class</p>';
      document.querySelectorAll('[data-pick]').forEach((b) => b.addEventListener('click', () => {
        currentStudent = students.find((s) => String(s.id) === b.dataset.pick);
        $('#cm-student-card').classList.remove('hidden');
        $('#cm-student-title').textContent = `${currentStudent.full_name} (${currentStudent.student_number})`;
        loadComments();
      }));
    };

    const fillSections = () => {
      const grade = $('#cm-grade').value;
      const secs = pairs.filter((p) => p.grade === grade);
      $('#cm-section').innerHTML = secs.map((p) => `<option value="${p.section}">${p.section || '—'}</option>`).join('') || '<option value="">—</option>';
      renderClass();
    };

    const loadComments = async () => {
      const listDiv = $('#cm-list');
      listDiv.innerHTML = '<p class="muted">Loading…</p>';
      try {
        const comments = await api(`/api/students/${currentStudent.id}/comments`);
        listDiv.innerHTML = comments.length === 0
          ? '<p class="muted">No comments yet</p>'
          : comments.map((c) => `
              <div class="question-card">
                <div class="q-head">
                  <div><strong>${c.author_name}</strong>
                    <span class="type-badge type-${c.visibility === 'both' ? 'multiple_choice' : c.visibility === 'parents' ? 'true_false' : 'explain'}">${c.visibility}</span>
                    <span class="muted">${fmtDate(c.created_at)}</span>
                  </div>
                  <div class="q-actions">
                    <button class="btn small" data-edit="${c.id}">Edit</button>
                    <button class="btn danger small" data-del="${c.id}">Delete</button>
                  </div>
                </div>
                <div>${c.body}</div>
              </div>`).join('');

        document.querySelectorAll('[data-edit]').forEach((b) => b.addEventListener('click', () => {
          const c = comments.find((x) => String(x.id) === b.dataset.edit);
          openModal(`
            <h3>Edit comment</h3>
            <form id="cm-edit-form">
              <label>Comment
                <textarea name="body" rows="3" required>${c.body}</textarea>
              </label>
              <div class="form-row" style="margin-top:10px">
                <label>Visible to
                  <select name="visibility">
                    <option value="both"${c.visibility === 'both' ? ' selected' : ''}>Parents and admin</option>
                    <option value="parents"${c.visibility === 'parents' ? ' selected' : ''}>Parents only</option>
                    <option value="admin"${c.visibility === 'admin' ? ' selected' : ''}>Admin only</option>
                  </select>
                </label>
              </div>
              <div class="modal-actions">
                <button type="button" class="btn secondary" id="cm-edit-cancel">Cancel</button>
                <button type="submit" class="btn">Save changes</button>
              </div>
              <div id="cm-edit-msg" class="msg"></div>
            </form>`);
          $('#cm-edit-cancel').addEventListener('click', closeModal);
          $('#cm-edit-form').addEventListener('submit', async (ev) => {
            ev.preventDefault();
            const f = new FormData(ev.target);
            const msg = $('#cm-edit-msg'); msg.textContent = ''; msg.className = 'msg';
            try {
              await api(`/api/comments/${c.id}`, {
                method: 'PUT',
                body: JSON.stringify({ body: f.get('body'), visibility: f.get('visibility') }),
              });
              closeModal();
              loadComments();
            } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
          });
        }));

        document.querySelectorAll('[data-del]').forEach((b) => b.addEventListener('click', async () => {
          if (!confirm('Delete this comment?')) return;
          try {
            await api(`/api/comments/${b.dataset.del}`, { method: 'DELETE' });
            loadComments();
          } catch (e) { alert(e.message); }
        }));
      } catch (e) {
        listDiv.innerHTML = `<p class="error">${e.message}</p>`;
      }
    };

    $('#cm-grade').addEventListener('change', fillSections);
    $('#cm-section').addEventListener('change', renderClass);
    $('#cm-close').addEventListener('click', () => { $('#cm-student-card').classList.add('hidden'); });

    $('#cm-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      if (!currentStudent) return;
      const f = new FormData(ev.target);
      const msg = $('#cm-msg'); msg.textContent = ''; msg.className = 'msg';
      try {
        await api(`/api/students/${currentStudent.id}/comments`, {
          method: 'POST',
          body: JSON.stringify({ body: f.get('body'), visibility: f.get('visibility') }),
        });
        msg.textContent = 'Comment saved';
        ev.target.reset();
        loadComments();
      } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
    });

    fillSections();
  } catch (e) {
    root.innerHTML = `<p class="error">${e.message}</p>`;
  }
}

// ---------- School profile (school admin) ----------
async function renderSchoolProfile(root) {
  try {
    const school = await api('/api/schools/me');
    root.innerHTML = `
      <h2 class="page-title">School profile</h2>
      <div class="card">
        <form id="school-profile-form">
          <div class="form-row">
            <label>Name<input name="name" value="${school.name || ''}" required /></label>
            <label>Address<input name="address" value="${school.address || ''}" /></label>
            <label>Phone<input name="phone" value="${school.phone || ''}" placeholder="0911222333" /></label>
            <label>Email<input name="email" type="email" value="${school.email || ''}" /></label>
            <label>Logo URL<input name="logo_url" value="${school.logo_url || ''}" placeholder="https://..." /></label>
          </div>
          <hr style="margin:16px 0" />
          <h4>Online payment (Chapa)</h4>
          <p class="muted">${school.chapa_configured ? 'Chapa is configured ✓' : 'Not configured — parents cannot pay online yet.'} Keys come from your own Chapa dashboard: Settings → API (Secret key) and Settings → Webhooks (Secret hash).</p>
          <div class="form-row">
            <label>Chapa Secret key<input name="chapa_secret_key" type="password" placeholder="${school.chapa_configured ? 'leave blank to keep the current key' : 'CHASECK-…'}" /></label>
            <label>Chapa Webhook secret<input name="chapa_webhook_secret" type="password" placeholder="the secret hash you set in Chapa → Webhooks" /></label>
          </div>
          <div class="muted" style="margin-top:10px">
            School code: <strong>${school.code}</strong> — fixed, cannot be changed.
          </div>
          <div style="margin-top:14px"><button class="btn" type="submit">Save changes</button></div>
          <div id="school-profile-msg" class="msg"></div>
        </form>
      </div>
      <div class="card">
        <h3>School logo</h3>
        ${school.logo_url
          ? `<img src="${school.logo_url}" alt="logo" style="max-height:90px;margin-bottom:10px" />`
          : '<p class="muted">No logo set — paste a Logo URL above or upload a file.</p>'}
        <div class="toolbar">
          <input type="file" id="school-logo-file" accept="image/png,image/jpeg" />
          <button class="btn" id="school-logo-upload">Upload logo</button>
        </div>
        <div id="school-logo-msg" class="msg"></div>
      </div>`;

    $('#school-profile-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const f = new FormData(ev.target);
      const msg = $('#school-profile-msg'); msg.textContent = ''; msg.className = 'msg';
      try {
        const body = {
          name: f.get('name'),
          address: f.get('address') || null,
          phone: f.get('phone') || null,
          email: f.get('email') || null,
          logo_url: f.get('logo_url') || null,
        };
        const ck = (f.get('chapa_secret_key') || '').trim();
        const cw = (f.get('chapa_webhook_secret') || '').trim();
        if (ck) body.chapa_secret_key = ck;
        if (cw) body.chapa_webhook_secret = cw;
        const updated = await api(`/api/schools/${school.id}`, {
          method: 'PUT',
          body: JSON.stringify(body),
        });
                currentSchool = updated;
        localStorage.setItem('school', JSON.stringify(updated));
        $('#school-name').textContent = updated.name;
        msg.textContent = 'Saved';
      } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
    });

    $('#school-logo-upload').addEventListener('click', async () => {
      const input = $('#school-logo-file');
      const msg = $('#school-logo-msg');
      msg.textContent = ''; msg.className = 'msg';
      if (!input.files || !input.files[0]) {
        msg.textContent = 'Choose a file first'; msg.className = 'msg err'; return;
      }
      const fd = new FormData();
      fd.append('file', input.files[0]);
      try {
        const res = await fetch(`${API_PREFIX}/api/schools/${school.id}/logo`, {
          method: 'POST',
          headers: { Authorization: `Bearer ${getToken()}` },
          body: fd,
        });
        if (!res.ok) {
          let d = res.statusText;
          try { d = (await res.json()).detail || d; } catch (_) {}
          throw new Error(d);
        }
        msg.textContent = 'Logo uploaded';
        renderSchoolProfile(root);
      } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
    });
  } catch (e) {
    root.innerHTML = `<p class="error">${e.message}</p>`;
  }
}

// ---------- Fees ----------
async function renderFees(root) {
  try {
    const [structures, summary] = await Promise.all([
      api('/api/fees/structures'),
      api('/api/fees/summary'),
    ]);
    root.innerHTML = `
      <h2 class="page-title">Fees</h2>
      <div class="card">
        <div class="toolbar">
          <div><strong>Billed:</strong> ${Number(summary.billed).toFixed(2)} ETB</div>
          <div><strong>Collected:</strong> ${Number(summary.collected).toFixed(2)} ETB</div>
          <div><strong>Outstanding:</strong> ${Number(summary.outstanding).toFixed(2)} ETB</div>
          <div><strong>Invoices:</strong> ${summary.invoices}</div>
          <button class="btn secondary small" id="fee-remind">Run fee reminders</button>
        </div>
      </div>
      <div class="card">
        <h3>Add fee</h3>
        <form id="fee-form">
          <div class="form-row">
            <label>Name<input name="name" required placeholder="Term 1 Tuition" /></label>
            <label>Amount (ETB)<input name="amount" type="number" step="0.01" min="1" required /></label>
            <label>Grade
              <select name="grade_level">
                <option value="">All grades</option>
                ${gradeOptions('')}
              </select>
            </label>
            <label>Section<input name="section" placeholder="A" /></label>
            <label>Academic year<input name="academic_year" required placeholder="2026/2027" /></label>
            <label>Term<input name="term" placeholder="Term 1" /></label>
            <label>Due date<input name="due_date" type="date" required /></label>
          </div>
          <div style="margin-top:14px"><button class="btn" type="submit">Create fee</button></div>
          <div id="fee-msg" class="msg"></div>
        </form>
      </div>
      <div class="card">
        <h3>Fee structures (${structures.length})</h3>
        <table>
          <thead><tr><th>#</th><th>Name</th><th>Grade</th><th>Amount</th><th>Due</th><th>Year</th><th>Active</th><th></th></tr></thead>
          <tbody>
            ${structures.map((f) => `
              <tr>
                <td>${f.id}</td><td>${f.name}</td>
                <td>${f.grade_level ? (GRADES.find(([v]) => v === f.grade_level) || [f.grade_level, f.grade_level])[1] : 'All grades'}${f.section ? ' / ' + f.section : ''}</td>
                <td>${Number(f.amount).toFixed(2)}</td>
                <td>${f.due_date}</td>
                <td>${f.academic_year}${f.term ? ' · ' + f.term : ''}</td>
                <td>${f.is_active ? '✓' : '✗'}</td>
                <td>
                  ${f.is_active ? `<button class="btn small" data-generate="${f.id}">Generate invoices</button>
                  <button class="btn small" data-edit-fee="${f.id}">Edit</button>
                  <button class="btn danger small" data-deactivate-fee="${f.id}">Deactivate</button>` : ''}
                </td>
              </tr>`).join('') || '<tr><td colspan="8" class="muted">No fee structures yet</td></tr>'}
          </tbody>
        </table>
      </div>
      <div class="card">
        <h3>Invoices</h3>
        <div class="toolbar">
          <label>Grade<select id="fee-filter-grade"><option value="">All</option>${gradeOptions('')}</select></label>
          <label>Status
            <select id="fee-filter-status">
              <option value="">All</option>
              <option value="unpaid">Unpaid</option>
              <option value="partial">Partial</option>
              <option value="overdue">Overdue</option>
              <option value="paid">Paid</option>
            </select>
          </label>
          <label>Search<input id="fee-filter-q" placeholder="Student name or number" /></label>
          <button class="btn" id="fee-load">Load invoices</button>
        </div>
        <div id="fee-invoices"></div>
      </div>`;

    $('#fee-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const f = new FormData(ev.target);
      const msg = $('#fee-msg'); msg.textContent = ''; msg.className = 'msg';
      try {
        await api('/api/fees/structures', {
          method: 'POST',
          body: JSON.stringify({
            name: f.get('name'),
            amount: Number(f.get('amount')),
            grade_level: f.get('grade_level') || null,
            section: f.get('section') || null,
            academic_year: f.get('academic_year'),
            term: f.get('term') || null,
            due_date: f.get('due_date'),
          }),
        });
        renderFees(root);
      } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
    });

    $('#fee-remind').addEventListener('click', async () => {
      try {
        const r = await api('/api/fees/reminders/run', { method: 'POST', body: JSON.stringify({}) });
        alert(`Queued ${r.created} reminder(s).`);
      } catch (e) { alert(e.message); }
    });

    document.querySelectorAll('[data-generate]').forEach((b) => b.addEventListener('click', async () => {
      if (!confirm('Generate invoices for all matching active students?')) return;
      try {
        const r = await api(`/api/fees/structures/${b.dataset.generate}/generate`, {
          method: 'POST',
          body: JSON.stringify({}),
        });
        alert(`Created ${r.created} invoices, skipped ${r.skipped} existing.`);
        renderFees(root);
      } catch (e) { alert(e.message); }
    }));

        document.querySelectorAll('[data-deactivate-fee]').forEach((b) => b.addEventListener('click', async () => {
      if (!confirm('Deactivate this fee? Existing invoices are kept.')) return;
      try {
        await api(`/api/fees/structures/${b.dataset.deactivateFee}`, { method: 'DELETE' });
        renderFees(root);
      } catch (e) { alert(e.message); }
    }));

    document.querySelectorAll('[data-edit-fee]').forEach((b) => b.addEventListener('click', () => {
      const fee = structures.find((x) => String(x.id) === b.dataset.editFee);
      openModal(`
        <h3>Edit fee</h3>
        <form id="edit-fee-form">
          <div class="form-row">
            <label>Name<input name="name" value="${fee.name}" required /></label>
            <label>Amount (ETB)<input name="amount" type="number" step="0.01" min="1" value="${Number(fee.amount)}" required /></label>
            <label>Grade
              <select name="grade_level">
                <option value="">All grades</option>
                ${gradeOptions(fee.grade_level || '')}
              </select>
            </label>
            <label>Section<input name="section" value="${fee.section || ''}" /></label>
            <label>Academic year<input name="academic_year" value="${fee.academic_year}" required /></label>
            <label>Term<input name="term" value="${fee.term || ''}" /></label>
            <label>Due date<input name="due_date" type="date" value="${fee.due_date}" required /></label>
          </div>
          <div class="modal-actions">
            <button type="button" class="btn secondary" id="edit-cancel">Cancel</button>
            <button type="submit" class="btn">Save changes</button>
          </div>
          <div id="edit-msg" class="msg"></div>
        </form>`);
      $('#edit-cancel').addEventListener('click', closeModal);
      $('#edit-fee-form').addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const ff = new FormData(ev.target);
        const msg = $('#edit-msg'); msg.textContent = ''; msg.className = 'msg';
        try {
          await api(`/api/fees/structures/${fee.id}`, {
            method: 'PUT',
            body: JSON.stringify({
              name: ff.get('name'),
              amount: Number(ff.get('amount')),
              grade_level: ff.get('grade_level') || null,
              section: ff.get('section') || null,
              academic_year: ff.get('academic_year'),
              term: ff.get('term') || null,
              due_date: ff.get('due_date'),
            }),
          });
          closeModal();
          renderFees(root);
        } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
      });
    }));

    const loadInvoices = async () => {
      const out = $('#fee-invoices');
      out.innerHTML = '<p class="muted">Loading…</p>';
      const params = new URLSearchParams();
      const grade = $('#fee-filter-grade').value;
      const st = $('#fee-filter-status').value;
      const q = $('#fee-filter-q').value.trim();
      if (grade) params.set('grade_level', grade);
      if (st) params.set('status', st);
      if (q) params.set('q', q);
      try {
        const rows = await api(`/api/fees/invoices?${params.toString()}`);
        out.innerHTML = rows.length === 0 ? '<p class="muted">No invoices</p>' : `
          <table>
            <thead><tr><th>#</th><th>Student</th><th>Fee</th><th>Amount</th><th>Paid</th><th>Balance</th><th>Due</th><th>Status</th><th></th></tr></thead>
            <tbody>
              ${rows.map((i) => `
                <tr>
                  <td>${i.id}</td>
                  <td>${i.student_name} <span class="muted">(${i.student_number})</span></td>
                  <td>${i.fee_name}</td>
                  <td>${Number(i.amount).toFixed(2)}</td>
                  <td>${Number(i.amount_paid).toFixed(2)}</td>
                  <td><strong>${Number(i.balance).toFixed(2)}</strong></td>
                  <td>${i.due_date}</td>
                  <td>${i.status}</td>
                  <td>${(i.status === 'unpaid' || i.status === 'partial' || i.status === 'overdue')
                    ? `<button class="btn small" data-pay="${i.id}" data-balance="${i.balance}">Record payment</button>
                       <button class="btn danger small" data-void="${i.id}">Void</button>` : ''}</td>
                </tr>`).join('')}
            </tbody>
          </table>`;

        document.querySelectorAll('[data-pay]').forEach((b) => b.addEventListener('click', () => {
          const invId = b.dataset.pay;
          const balance = Number(b.dataset.balance);
          openModal(`
            <h3>Record payment — invoice ${invId}</h3>
            <form id="pay-form">
              <div class="form-row">
                <label>Amount (ETB)<input name="amount" type="number" step="0.01" min="0.01" value="${balance.toFixed(2)}" required /></label>
                <label>Method
                  <select name="method">
                    <option value="cash">Cash</option>
                    <option value="bank">Bank transfer</option>
                  </select>
                </label>
              </div>
              <div class="modal-actions">
                <button type="button" class="btn secondary" id="pay-cancel">Cancel</button>
                <button type="submit" class="btn">Save payment</button>
              </div>
              <div id="pay-msg" class="msg"></div>
            </form>`);
          $('#pay-cancel').addEventListener('click', closeModal);
          $('#pay-form').addEventListener('submit', async (ev) => {
            ev.preventDefault();
            const f = new FormData(ev.target);
            const msg = $('#pay-msg'); msg.textContent = ''; msg.className = 'msg';
            try {
              await api(`/api/fees/invoices/${invId}/payments`, {
                method: 'POST',
                body: JSON.stringify({ amount: Number(f.get('amount')), method: f.get('method') }),
              });
              closeModal();
              renderFees(root);
            } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
          });
        }));

        document.querySelectorAll('[data-void]').forEach((b) => b.addEventListener('click', async () => {
          if (!confirm('Void this invoice? It will no longer count toward totals.')) return;
          try {
            await api(`/api/fees/invoices/${b.dataset.void}/void`, { method: 'POST', body: JSON.stringify({}) });
            await loadInvoices();
          } catch (e) { alert(e.message); }
        }));
      } catch (e) {
        out.innerHTML = `<p class="error">${e.message}</p>`;
      }
    };

    $('#fee-load').addEventListener('click', loadInvoices);
    loadInvoices();
  } catch (e) {
    root.innerHTML = `<p class="error">${e.message}</p>`;
  }
}

// ---------- Kindergarten (admin view) ----------
async function renderKg(root) {
  try {
    const now = new Date();
    const todayIso = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
    const students = await api('/api/kg/students');

    root.innerHTML = `
      <h2 class="page-title">Kindergarten</h2>
      <div class="card">
        <div class="toolbar">
          <label>Date<input id="kg-date" type="date" value="${todayIso}" /></label>
          <button class="btn" id="kg-load">Load reports</button>
        </div>
        <div id="kg-msg" class="muted"></div>
      </div>
      <div class="card">
        <h3>KG students (${students.length})</h3>
        <table>
          <thead><tr><th>#</th><th>Student</th><th>Class</th><th>Mood</th><th>Meals</th><th>Nap</th><th>Toileting</th><th>Notes</th><th></th></tr></thead>
          <tbody>
            ${students.map((s) => `
              <tr>
                <td>${s.id}</td>
                <td>${s.full_name} <span class="muted">(${s.student_number})</span></td>
                <td>${(GRADES.find(([v]) => v === s.grade_level) || [s.grade_level, s.grade_level])[1]}${s.section ? ' / ' + s.section : ''}</td>
                <td data-mood="${s.id}">—</td>
                <td data-meals="${s.id}">—</td>
                <td data-nap="${s.id}">—</td>
                <td data-toil="${s.id}">—</td>
                <td data-notes="${s.id}">—</td>
                <td><button class="btn small" data-obs="${s.id}">Observations</button></td>
                            </tr>`).join('') || '<tr><td colspan="9" class="muted">No kindergarten students</td></tr>'}
          </tbody>
        </table>
      </div>

      <div class="card">
        <h3>Daily report</h3>
        <form id="kg-report-form">
          <div class="form-row">
            <label>Student<select name="student_id" required>${students.map((s) => `<option value="${s.id}">${s.full_name}</option>`).join('')}</select></label>
            <label>Date<input name="date" type="date" value="${todayIso}" required /></label>
            <label>Mood
              <select name="mood"><option value="">—</option><option>happy</option><option>calm</option><option>tired</option><option>upset</option></select>
            </label>
            <label>Nap (min)<input name="nap_minutes" type="number" min="0" /></label>
            <label>Toileting<input name="toileting" /></label>
          </div>
          <div class="form-row" style="margin-top:10px">
            <label>Breakfast<select name="breakfast"><option value="all">All</option><option value="some">Some</option><option value="none">None</option></select></label>
            <label>Lunch<select name="lunch"><option value="all">All</option><option value="some">Some</option><option value="none">None</option></select></label>
            <label>Snack<select name="snack"><option value="all">All</option><option value="some">Some</option><option value="none">None</option></select></label>
            <label>Visible to parent<input type="checkbox" name="visible" checked /></label>
          </div>
          <div class="form-row" style="margin-top:10px">
            <label style="grid-column: 1 / -1">Notes<textarea name="notes" rows="2"></textarea></label>
          </div>
          <div style="margin-top:12px"><button class="btn" type="submit">Save daily report</button></div>
          <div id="kg-report-msg" class="msg"></div>
        </form>
      </div>

      <div class="card">
        <h3>Add observation</h3>
        <form id="kg-obs-form">
          <div class="form-row">
            <label>Student<select name="student_id" required>${students.map((s) => `<option value="${s.id}">${s.full_name}</option>`).join('')}</select></label>
            <label>Date<input name="observed_on" type="date" value="${todayIso}" required /></label>
            <label>Domain
              <select name="domain">
                <option value="social_emotional">Social / emotional</option>
                <option value="language">Language</option>
                <option value="motor">Motor</option>
                <option value="cognitive">Cognitive</option>
                <option value="other">Other</option>
              </select>
            </label>
            <label>Level
              <select name="level"><option value="">—</option><option value="emerging">Emerging</option><option value="developing">Developing</option><option value="secure">Secure</option></select>
            </label>
          </div>
          <div class="form-row" style="margin-top:10px">
            <label style="grid-column: 1 / -1">Observation<textarea name="note" rows="2" required></textarea></label>
          </div>
          <div style="margin-top:12px"><button class="btn" type="submit">Save observation</button></div>
          <div id="kg-obs-msg" class="msg"></div>
        </form>
      </div>`;

    const loadReports = async () => {
      const date = $('#kg-date').value;
      const msg = $('#kg-msg'); msg.textContent = 'Loading…';
      try {
        const reports = await api(`/api/kg/reports?date=${date}`);
        const byStudent = {};
        reports.forEach((r) => { byStudent[r.student_id] = r; });
        students.forEach((s) => {
          const r = byStudent[s.id];
          document.querySelector(`[data-mood="${s.id}"]`).textContent = r && r.mood ? r.mood : '—';
          document.querySelector(`[data-meals="${s.id}"]`).textContent =
            r && r.meals && r.meals.length ? r.meals.map((m) => `${m.meal}: ${m.status}`).join(', ') : '—';
          document.querySelector(`[data-nap="${s.id}"]`).textContent = r && r.nap_minutes ? r.nap_minutes + ' min' : '—';
          document.querySelector(`[data-toil="${s.id}"]`).textContent = r && r.toileting ? r.toileting : '—';
          document.querySelector(`[data-notes="${s.id}"]`).textContent = r && r.notes ? r.notes : '—';
        });
        msg.textContent = `Loaded ${reports.length} report(s) for ${date}`;
      } catch (e) {
        msg.textContent = e.message;
      }
    };

    $('#kg-load').addEventListener('click', loadReports);

    document.querySelectorAll('[data-obs]').forEach((b) => b.addEventListener('click', async () => {
      const s = students.find((x) => String(x.id) === b.dataset.obs);
      try {
        const obs = await api(`/api/kg/observations?student_id=${s.id}`);
        openModal(`
          <h3>Observations — ${s.full_name}</h3>
          <div>
            ${obs.length === 0 ? '<p class="muted">No observations yet</p>' : obs.map((o) => `
              <div class="question-card">
                <div><strong>${o.observed_on}</strong> · ${o.domain}${o.level ? ' · ' + o.level : ''}</div>
                <div>${o.note}</div>
              </div>`).join('')}
          </div>
          <div class="modal-actions"><button type="button" class="btn secondary" id="obs-close">Close</button></div>`);
        $('#obs-close').addEventListener('click', closeModal);
            } catch (e) { alert(e.message); }
    }));

    $('#kg-report-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const f = new FormData(ev.target);
      const msg = $('#kg-report-msg'); msg.textContent = ''; msg.className = 'msg';
      try {
        await api('/api/kg/reports', {
          method: 'POST',
          body: JSON.stringify({
            student_id: Number(f.get('student_id')),
            date: f.get('date'),
            mood: f.get('mood') || null,
            meals: [
              { meal: 'breakfast', status: f.get('breakfast') },
              { meal: 'lunch', status: f.get('lunch') },
              { meal: 'snack', status: f.get('snack') },
            ],
            nap_minutes: f.get('nap_minutes') ? Number(f.get('nap_minutes')) : null,
            toileting: f.get('toileting') || null,
            notes: f.get('notes') || null,
            visible_to_parent: !!f.get('visible'),
          }),
        });
        msg.textContent = 'Daily report saved';
        loadReports();
      } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
    });

    $('#kg-obs-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const f = new FormData(ev.target);
      const msg = $('#kg-obs-msg'); msg.textContent = ''; msg.className = 'msg';
      try {
        await api('/api/kg/observations', {
          method: 'POST',
          body: JSON.stringify({
            student_id: Number(f.get('student_id')),
            domain: f.get('domain'),
            note: f.get('note'),
            level: f.get('level') || null,
            observed_on: f.get('observed_on'),
            visible_to_parent: true,
          }),
        });
        msg.textContent = 'Observation saved';
        ev.target.reset();
      } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
    });

    loadReports();
  } catch (e) {
    root.innerHTML = `<p class="error">${e.message}</p>`;
  }
}

// ---------- Announcements ----------
async function renderAnnouncements(root) {
  try {
    const items = await api('/api/announcements/');
    root.innerHTML = `
      <h2 class="page-title">Announcements</h2>
      <div class="card">
        <h3>New announcement</h3>
        <form id="ann-form">
          <div class="form-row">
            <label>Title<input name="title" required /></label>
            <label>Audience
              <select name="audience">
                <option value="parents">Parents</option>
                <option value="all">Everyone</option>
              </select>
            </label>
            <label>Urgent
              <input type="checkbox" name="is_urgent" />
            </label>
          </div>
          <div class="form-row" style="margin-top:10px">
            <label style="grid-column: 1 / -1">Message<textarea name="body" rows="3" required></textarea></label>
          </div>
          <div style="margin-top:14px"><button class="btn" type="submit">Publish</button></div>
          <div id="ann-msg" class="msg"></div>
        </form>
      </div>
      <div class="card">
        <h3>Published (${items.length})</h3>
        <div id="ann-list">
          ${items.length === 0 ? '<p class="muted">No announcements yet</p>' : items.map((a) => `
            <div class="question-card">
              <div class="q-head">
                <div><strong>${a.title}</strong>
                  ${a.is_urgent ? '<span class="type-badge type-explain">URGENT</span>' : ''}
                  <span class="type-badge type-${a.audience === 'parents' ? 'true_false' : 'multiple_choice'}">${a.audience}</span>
                  <span class="muted">${a.created_at ? new Date(a.created_at).toLocaleDateString('en-GB', { day: '2-digit', month: '2-digit', year: '2-digit' }) : ''}</span>
                </div>
                <div class="q-actions"><button class="btn danger small" data-ann-del="${a.id}">Delete</button></div>
              </div>
              <div>${a.body}</div>
            </div>`).join('')}
        </div>
      </div>`;

    $('#ann-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const f = new FormData(ev.target);
      const msg = $('#ann-msg'); msg.textContent = ''; msg.className = 'msg';
      try {
        await api('/api/announcements/', {
          method: 'POST',
          body: JSON.stringify({
            title: f.get('title'),
            body: f.get('body'),
            audience: f.get('audience'),
            is_urgent: !!f.get('is_urgent'),
          }),
        });
        renderAnnouncements(root);
      } catch (e) { msg.textContent = e.message; msg.className = 'msg err'; }
    });

    document.querySelectorAll('[data-ann-del]').forEach((b) => b.addEventListener('click', async () => {
      if (!confirm('Delete this announcement?')) return;
      try {
        await api(`/api/announcements/${b.dataset.annDel}`, { method: 'DELETE' });
        renderAnnouncements(root);
      } catch (e) { alert(e.message); }
    }));
  } catch (e) {
    root.innerHTML = `<p class="error">${e.message}</p>`;
  }
}

// ---------- boot ----------
document.addEventListener('DOMContentLoaded', () => {
  $('#login-form').addEventListener('submit', login);
  $('#btn-logout').addEventListener('click', () => logout(true));
  window.addEventListener('hashchange', () => { if (getToken()) route(); });
  $('#in-username').addEventListener('input', () => {
    const isSuper = $('#in-username').value.trim() === 'superadmin';
    $('#school-code-label').style.display = isSuper ? 'none' : '';
    $('#in-school').disabled = isSuper;
    $('#in-school').required = !isSuper;
    if (isSuper) $('#in-school').value = '';
  });
  bootApp();
});