import os
import time
import traceback

from dotenv import load_dotenv
from flask import Blueprint, render_template, request
from PIL import Image
from google import genai

load_dotenv()

disease_bp = Blueprint("disease", __name__)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


@disease_bp.route("/disease-detection", methods=["GET", "POST"])
def disease_detection():

    result = None
    error = None

    if request.method == "POST":

        crop_name = request.form.get("crop_name", "").strip()
        uploaded_file = request.files.get("leaf_image")

        if not crop_name:
            error = "Please enter the crop name."

        elif not uploaded_file or uploaded_file.filename == "":
            error = "Please upload a leaf image."

        elif not allowed_file(uploaded_file.filename):
            error = "Please upload PNG, JPG, JPEG or WEBP image."

        else:
            try:
                image = Image.open(uploaded_file.stream)
                image.verify()

                uploaded_file.stream.seek(0)
                image = Image.open(uploaded_file.stream).convert("RGB")

                api_key = os.getenv("GEMINI_API_KEY")

                if not api_key:
                    raise ValueError(
                        "Gemini API key is missing. "
                        "Check your .env file."
                    )

                client = genai.Client(api_key=api_key)

                prompt = f"""
                You are an agricultural crop disease detection assistant.

                Crop name: {crop_name}

                Examine the uploaded leaf image carefully.

                Give the following information:
                1. Disease name or say Healthy if no disease is visible.
                2. Visible symptoms.
                3. Possible causes.
                4. Recommended treatment.
                5. Prevention methods.

                If the image is unclear, explain that the disease cannot
                be identified confidently. Do not invent a diagnosis.
                Give simple and practical advice to farmers.
                """

                model_name = "gemini-3.5-flash-lite"

                for attempt in range(3):
                    try:
                        response = client.models.generate_content(
                            model=model_name,
                            contents=[prompt, image]
                        )

                        result = response.text
                        break

                    except Exception as e:
                        if (
                            "503" in str(e)
                            or "UNAVAILABLE" in str(e)
                        ):
                            if attempt < 2:
                                time.sleep(2 ** (attempt + 1))
                            else:
                                error = (
                                    "AI service is busy. Please try again "
                                    "after a few minutes."
                                )
                        else:
                            raise

            except Exception as e:
                traceback.print_exc()
                error = f"Detection failed: {str(e)}"

    return render_template(
        "disease.html",
        result=result,
        error=error
    )