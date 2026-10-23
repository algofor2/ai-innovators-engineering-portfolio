/**
 * SmartScale.AI — Light Theme Landing Page Script
 * Features: Mobile drawer toggle, Copy buttons, Lead form handler, ROI calculator
 */

document.addEventListener('DOMContentLoaded', () => {

  // --- 1. Mobile Drawer Toggle ---
  const mobileToggle = document.getElementById('mobile-toggle');
  const navLinks = document.getElementById('nav-links');

  if (mobileToggle && navLinks) {
    mobileToggle.addEventListener('click', () => {
      navLinks.classList.toggle('active');
    });

    // Close menu when link clicked
    navLinks.querySelectorAll('a').forEach(link => {
      link.addEventListener('click', () => {
        navLinks.classList.remove('active');
      });
    });
  }

  // --- 2. Copy Code Buttons ---
  const copyBtns = document.querySelectorAll('.code-copy-btn');
  copyBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      const container = btn.closest('.code-container');
      const codeBox = container ? container.querySelector('.code-box') : null;
      if (codeBox) {
        const textToCopy = codeBox.innerText;
        navigator.clipboard.writeText(textToCopy).then(() => {
          const originalText = btn.textContent;
          btn.textContent = 'Copied!';
          btn.style.background = '#10B981';
          btn.style.color = '#FFFFFF';
          setTimeout(() => {
            btn.textContent = originalText;
            btn.style.background = 'rgba(255, 255, 255, 0.1)';
            btn.style.color = '#CBD5E1';
          }, 2000);
        });
      }
    });
  });

  // --- 3. Interactive ROI Calculator ---
  const serverInput = document.getElementById('server-count');
  const costInput = document.getElementById('avg-cost');
  
  const serverVal = document.getElementById('server-count-val');
  const costVal = document.getElementById('avg-cost-val');

  const currentSpendEl = document.getElementById('current-spend');
  const estimatedSavingsEl = document.getElementById('estimated-savings');
  const annualSavingsEl = document.getElementById('annual-savings');

  function updateROICalculations() {
    if (!serverInput || !costInput) return;

    const servers = parseInt(serverInput.value, 10);
    const avgCost = parseInt(costInput.value, 10);

    if (serverVal) serverVal.textContent = servers;
    if (costVal) costVal.textContent = `$${avgCost}`;

    const monthlySpend = servers * avgCost;
    const monthlySavings = Math.round(monthlySpend * 0.40); // 40% average savings
    const annualSavings = monthlySavings * 12;

    if (currentSpendEl) currentSpendEl.textContent = `$${monthlySpend.toLocaleString()}`;
    if (estimatedSavingsEl) estimatedSavingsEl.textContent = `$${monthlySavings.toLocaleString()} / mo`;
    if (annualSavingsEl) annualSavingsEl.textContent = `$${annualSavings.toLocaleString()} / yr`;
  }

  if (serverInput && costInput) {
    serverInput.addEventListener('input', updateROICalculations);
    costInput.addEventListener('input', updateROICalculations);
    updateROICalculations();
  }

  // --- 4. Simulated Telegram Notification Buttons ---
  const approveBtn = document.getElementById('sim-approve');
  const rejectBtn = document.getElementById('sim-reject');
  const tgMsg = document.querySelector('.tg-msg');

  if (approveBtn && tgMsg) {
    approveBtn.addEventListener('click', () => {
      approveBtn.disabled = true;
      if (rejectBtn) rejectBtn.disabled = true;
      approveBtn.style.opacity = '0.5';

      tgMsg.innerHTML = `
        <strong>🖥 SmartScale.AI — Capacity Alert</strong><br/>
        <em>Node: prod-api-cluster-01</em><br/><br/>
        ✅ <strong>ACTION EXECUTED:</strong> Droplet successfully resized to <code>2vCPU / 2GB</code>!<br/>
        ⚡ <strong>Status Check:</strong> All health endpoints green (200 OK).<br/>
        💰 <strong>Monthly Cost Impact:</strong> +$0.20/day
      `;
    });
  }

  if (rejectBtn && tgMsg) {
    rejectBtn.addEventListener('click', () => {
      if (approveBtn) approveBtn.disabled = true;
      rejectBtn.disabled = true;
      rejectBtn.style.opacity = '0.5';

      tgMsg.innerHTML = `
        <strong>🖥 SmartScale.AI — Capacity Alert</strong><br/>
        <em>Node: prod-api-cluster-01</em><br/><br/>
        ❌ <strong>ACTION REJECTED:</strong> Resize cancelled by user.<br/>
        ℹ️ Monitoring continues on <code>1vCPU / 1GB</code>.
      `;
    });
  }

});
