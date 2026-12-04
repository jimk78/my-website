function toggleDarkMode() {
    document.body.classList.toggle("dark");
}

function toggleMenu() {
    document.getElementById("menu").classList.toggle("show");
}

function closeMenu() {
    document.getElementById("menu").classList.remove("show");
}

function changeTitle() {
    document.getElementById("title").textContent =
function showPage(pageName) {
    document.querySelectorAll(".page").forEach(function(page) {
        page.classList.remove("active");
    });

    const selectedPage = document.getElementById(pageName);

    if (selectedPage) {
        selectedPage.classList.add("active");
    }
}        "Welcome! Thank you for visiting.";
}

document.getElementById("contactForm").addEventListener("submit", function(event) {
    event.preventDefault();

    let name = document.getElementById("name").value;

    document.getElementById("status").textContent =
        "Thank you, " + name + "! Your form is ready.";

    this.reset();
});
