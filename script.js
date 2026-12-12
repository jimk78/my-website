

function toggleDarkMode() {
    document.body.classList.toggle("dark");
}

function toggleMenu() {
    document.getElementById("menu")?.classList.toggle("show");
}

function closeMenu() {
    document.getElementById("menu")?.classList.remove("show");
}

function changeTitle() {
    const title = document.getElementById("title");

    if (title) {
        title.textContent =
            "Welcome! Thank you for visiting.";
    }
}

function showPage(pageName) {
    document.querySelectorAll(".page").forEach(function(page) {
        page.classList.remove("active");
    });

    const selectedPage = document.getElementById(pageName);

    if (selectedPage) {
        selectedPage.classList.add("active");
    }
}

document.addEventListener("DOMContentLoaded", function() {

    const contactForm = document.getElementById("contactForm");

    if (contactForm) {
        contactForm.addEventListener("submit", function(event) {
            event.preventDefault();

            const name = document.getElementById("name").value;

            document.getElementById("status").textContent =
                "Thank you, " + name + "! Your form is ready.";

            this.reset();
        });
    }

});
