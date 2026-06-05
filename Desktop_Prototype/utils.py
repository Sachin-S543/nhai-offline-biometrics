import cv2

def is_image_blurry(image, threshold=70.0):
    """
    Detects if an image frame is blurry using the variance of the Laplacian.
    Args:
        image: OpenCV BGR frame.
        threshold: Variance threshold below which an image is considered blurry.
                   A value of 70-100 is standard. We use 70 for compatibility
                   with diverse low-light webcams.
    Returns:
        (is_blurry, variance): Boolean flag and calculated variance score.
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    variance = cv2.Laplacian(gray, cv2.CV_64F).var()
    return variance < threshold, variance
