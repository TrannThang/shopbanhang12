// Sidebar toggle for mobile
const sidebar = document.getElementById('sidebar');
const overlay = document.getElementById('sidebarOverlay');
const toggleBtn = document.getElementById('sidebarToggle');
const closeBtn = document.getElementById('sidebarClose');

function openSidebar() {
  sidebar && sidebar.classList.add('open');
  overlay && overlay.classList.add('show');
}
function closeSidebar() {
  sidebar && sidebar.classList.remove('open');
  overlay && overlay.classList.remove('show');
}

toggleBtn && toggleBtn.addEventListener('click', openSidebar);
closeBtn && closeBtn.addEventListener('click', closeSidebar);
overlay && overlay.addEventListener('click', closeSidebar);

// Format number as VND
function formatCurrency(n) {
  return new Intl.NumberFormat('vi-VN').format(Math.round(n)) + 'đ';
}
