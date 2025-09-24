document.addEventListener('DOMContentLoaded', function() {
    // Sidebar toggle
    const sidebarCollapse = document.getElementById('sidebarCollapse');
    const sidebar = document.getElementById('sidebar');
    const content = document.getElementById('content');

    if (sidebarCollapse) {
        sidebarCollapse.addEventListener('click', function() {
            sidebar.classList.toggle('active');
            content.classList.toggle('active');
        });
    }

    // Close sidebar on mobile when clicking outside
    document.addEventListener('click', function(event) {
        const isClickInside = sidebar?.contains(event.target) || 
                            sidebarCollapse?.contains(event.target);
        
        if (!isClickInside && window.innerWidth <= 768) {
            sidebar.classList.add('active');
            content.classList.add('active');
        }
    });

    // Handle submenu active state
    const currentUrl = window.location.pathname;
    const productSubmenu = document.getElementById('productSubmenu');
    
    if (productSubmenu && currentUrl.includes('/product/')) {
        productSubmenu.classList.add('show');
    }

    // Initialize tooltips
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });

    // Handle form validation
    const forms = document.querySelectorAll('.needs-validation');
    Array.from(forms).forEach(form => {
        form.addEventListener('submit', event => {
            if (!form.checkValidity()) {
                event.preventDefault();
                event.stopPropagation();
            }
            form.classList.add('was-validated');
        }, false);
    });

    // Handle Select2 initialization
    if (typeof jQuery !== 'undefined' && typeof $.fn.select2 !== 'undefined') {
        $('.select2-multiple').select2({
            theme: 'default',
            width: '100%',
            placeholder: function() {
                return $(this).data('placeholder') || 'Select options';
            },
            allowClear: true,
            closeOnSelect: false
        });
    }

    // Handle image preview
    const imageInput = document.getElementById('images');
    const imagePreview = document.getElementById('image-preview');

    if (imageInput && imagePreview) {
        imageInput.addEventListener('change', function() {
            imagePreview.innerHTML = '';
            for (let file of this.files) {
                const reader = new FileReader();
                reader.onload = function(e) {
                    const div = document.createElement('div');
                    div.className = 'col-auto';
                    div.innerHTML = `
                        <div class="card" style="width: 120px;">
                            <img src="${e.target.result}" class="card-img-top" style="height: 120px; object-fit: cover;">
                        </div>
                    `;
                    imagePreview.appendChild(div);
                }
                reader.readAsDataURL(file);
            }
        });
    }

    // Handle secondary navigation active state
    const secondaryNavLinks = document.querySelectorAll('.navbar-nav .nav-link');
    secondaryNavLinks.forEach(link => {
        if (link.getAttribute('href') === currentUrl) {
            link.classList.add('active');
        }
    });
}); 