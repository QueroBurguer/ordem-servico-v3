document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('tr[data-href]').forEach(row => {
    row.addEventListener('click', event => {
      if (event.target.closest('a, button, input, select, textarea')) return;
      window.location.href = row.dataset.href;
    });
  });

  const serviceSelect = document.getElementById('serviceSelect');
  const estimatedPrice = document.getElementById('estimatedPrice');
  const checklistText = document.getElementById('checklistText');
  if (serviceSelect) {
    serviceSelect.addEventListener('change', () => {
      const option = serviceSelect.selectedOptions[0];
      if (!option) return;
      if (estimatedPrice && !estimatedPrice.value && option.dataset.price) {
        estimatedPrice.value = Number(option.dataset.price).toFixed(2);
      }
      if (checklistText && !checklistText.value.trim() && option.dataset.checklist) {
        checklistText.value = option.dataset.checklist;
      }
    });
  }

  setTimeout(() => {
    document.querySelectorAll('.flash').forEach(el => {
      el.style.opacity = '0';
      el.style.transform = 'translateY(-6px)';
      el.style.transition = '.25s ease';
    });
  }, 4500);
});
