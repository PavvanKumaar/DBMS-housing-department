document.addEventListener('DOMContentLoaded', () => {
  // forms
  const applicantForm = document.getElementById('applicantForm');
  const assignForm = document.getElementById('assignForm');
  const maintForm = document.getElementById('maintForm');

  const applicantMsg = document.getElementById('applicant_msg');
  const assignMsg = document.getElementById('assign_msg');
  const maintMsg = document.getElementById('maint_msg');

  // Add Applicant form handler
  applicantForm?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const payload = {
      name: document.getElementById('app_name').value,
      gender: document.getElementById('app_gender').value,
      telephone: document.getElementById('app_telephone').value,
      dob: document.getElementById('app_dob').value,
      p_telephone: document.getElementById('app_ptelephone').value,
      pname: document.getElementById('app_pname').value,
      house_no: document.getElementById('app_house_no').value,
      street: document.getElementById('app_street').value,
      place: document.getElementById('app_place').value,
      state: document.getElementById('app_state').value,
      zip_code: document.getElementById('app_zip').value,
      dept: document.getElementById('app_dept').value,
      m_status: document.getElementById('app_mstatus').value,
      coll_name: document.getElementById('app_coll').value,
      app_id: document.getElementById('app_id').value,
      app_vill_pref1: document.getElementById('app_vill_pref1').value,
      app_apt_pref1: document.getElementById('app_apt_pref1').value,
      app_vill_pref2: document.getElementById('app_vill_pref2').value,
      app_apt_pref2: document.getElementById('app_apt_pref2').value,
      app_vill_pref3: document.getElementById('app_vill_pref3').value,
      app_apt_pref3: document.getElementById('app_apt_pref3').value
    };
    const res = await fetch('/api/add_applicant', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(payload) });
    const j = await res.json();
    if (j.status === 'ok') { applicantMsg.textContent = j.message; applicantForm.reset(); updateRecords(); } else applicantMsg.textContent = j.message;
  });

  // Assign Resident form handler
  assignForm?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const payload = {
      app_id: document.getElementById('assign_app_id').value
    };
    const res = await fetch('/api/assign_resident', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(payload) });
    const j = await res.json();
    if (j.status === 'ok') { assignMsg.textContent = j.message; assignForm.reset(); updateRecords(); } else assignMsg.textContent = j.message;
  });

  // Maintenance form handler
  maintForm?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const payload = {
      req_id: document.getElementById('req_id').value,
      date_fix: document.getElementById('date_fix').value || null,
      sub_date: document.getElementById('sub_date').value,
      prob_desc: document.getElementById('prob_desc').value,
      has_res_id: document.getElementById('has_res_id').value,
      for_apt_id: document.getElementById('for_apt_id').value
    };
    const res = await fetch('/api/add_maint', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(payload) });
    const j = await res.json();
    if (j.status === 'ok') { maintMsg.textContent = j.message; maintForm.reset(); updateRecords(); } else maintMsg.textContent = j.message;
  });

  // fetch fresh records and repopulate tables and dropdowns
  async function updateRecords() {
    const res = await fetch('/api/records');
    if (!res.ok) return;
    const data = await res.json();
    // Update applicants table
    const applicantsTbody = document.querySelector('#applicantsTable tbody');
    if (applicantsTbody) {
      applicantsTbody.innerHTML = '';
      data.applicants.forEach(a => {
        const tr = document.createElement('tr');
        tr.innerHTML = `<td>${a.app_id || '-'}</td><td>${a.name || '-'}</td><td>${a.telephone || '-'}</td><td>${a.app_vill_pref1 || '-'}</td><td>${a.app_apt_pref1 || '-'}</td><td>${a.app_vill_pref2 || '-'}</td><td>${a.app_apt_pref2 || '-'}</td><td>${a.app_vill_pref3 || '-'}</td><td>${a.app_apt_pref3 || '-'}</td>`;
        applicantsTbody.appendChild(tr);
      });
    }
    // Update residents table
    const residentsTbody = document.querySelector('#residentsTable tbody');
    if (residentsTbody) {
      residentsTbody.innerHTML = '';
      data.residents.forEach(r => {
        const tr = document.createElement('tr');
        tr.innerHTML = `<td>${r.res_id || '-'}</td><td>${r.name || '-'}</td><td>${r.telephone || '-'}</td><td>${r.res_apt_id || '-'}</td>`;
        residentsTbody.appendChild(tr);
      });
    }
    // Update categories table
    const categoriesTbody = document.querySelector('#categoriesTable tbody');
    if (categoriesTbody) {
      categoriesTbody.innerHTML = '';
      data.categories.forEach(c => {
        const tr = document.createElement('tr');
        tr.innerHTML = `<td>${c.cat_no || '-'}</td><td>${c.ac_status || '-'}</td><td>${c.no_bed || '-'}</td><td>${c.f_status || '-'}</td><td>${c.dw_status || '-'}</td>`;
        categoriesTbody.appendChild(tr);
      });
    }
    // Update free apartments table
    const freeAptsTbody = document.querySelector('#freeAptsTable tbody');
    if (freeAptsTbody) {
      freeAptsTbody.innerHTML = '';
      data.freeApartments.forEach(f => {
        const tr = document.createElement('tr');
        tr.innerHTML = `<td>${f.apt_id || '-'}</td><td>${f.apt_no || '-'}</td><td>${f.vill_no || '-'}</td><td>${f.apt_cat_no || '-'}</td>`;
        freeAptsTbody.appendChild(tr);
      });
    }
    // Update dropdowns
    const assignSel = document.getElementById('assign_app_id');
    if (assignSel) {
      assignSel.innerHTML = '<option value="">Select Applicant</option>';
      data.applicants.forEach(a => {
        const opt = document.createElement('option'); opt.value = a.app_id; opt.text = `${a.app_id} - ${a.name}`;
        assignSel.appendChild(opt);
      });
    }
    const hasResSel = document.getElementById('has_res_id');
    if (hasResSel) {
      hasResSel.innerHTML = '<option value="">Select Resident</option>';
      data.residents.forEach(r => {
        const opt = document.createElement('option'); opt.value = r.res_id; opt.text = `${r.res_id} - ${r.name}`;
        hasResSel.appendChild(opt);
      });
    }
    const forAptSel = document.getElementById('for_apt_id');
    if (forAptSel) {
      forAptSel.innerHTML = '<option value="">Affect Apartment (optional)</option>';
      data.apartments.forEach(a => {
        const opt = document.createElement('option'); opt.value = a.apt_id; opt.text = `${a.apt_id} - Apt ${a.apt_no} (Vill ${a.vill_no})`;
        forAptSel.appendChild(opt);
      });
    }
  }

  // initial update
  updateRecords();
});