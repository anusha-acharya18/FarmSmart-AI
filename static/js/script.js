document.addEventListener("DOMContentLoaded", function () {
    console.log("FarmSmart AI is ready!");

    const featureCards = document.querySelectorAll(".feature-card");

    featureCards.forEach(function (card) {
        card.addEventListener("click", function () {
            console.log("FarmSmart AI feature selected:", card.querySelector("h3").textContent);
        });
    });
});