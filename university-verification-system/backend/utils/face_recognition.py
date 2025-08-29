import torch
import torch.nn.functional as F
from facenet_pytorch import MTCNN, InceptionResnetV1
import cv2
import numpy as np
from PIL import Image
import os
from typing import List, Tuple, Optional, Dict
import base64
from io import BytesIO

class FaceRecognitionSystem:
    def __init__(self, device=None):
        """
        Initialize the face recognition system with MTCNN and InceptionResnetV1
        """
        self.device = device or ('cuda' if torch.cuda.is_available() else 'cpu')
        print(f"Using device: {self.device}")
        
        # Initialize MTCNN for face detection
        self.mtcnn = MTCNN(
            image_size=160,
            margin=0,
            min_face_size=20,
            thresholds=[0.6, 0.7, 0.7],
            factor=0.709,
            post_process=True,
            device=self.device
        )
        
        # Initialize InceptionResnetV1 for face embeddings
        self.resnet = InceptionResnetV1(pretrained='vggface2').eval().to(self.device)
        
        print("Face recognition system initialized successfully!")
    
    def detect_faces(self, image: np.ndarray) -> List[np.ndarray]:
        """
        Detect faces in an image and return face tensors
        """
        try:
            # Convert BGR to RGB (OpenCV uses BGR, PIL uses RGB)
            if len(image.shape) == 3 and image.shape[2] == 3:
                image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            else:
                image_rgb = image
            
            # Convert to PIL Image
            pil_image = Image.fromarray(image_rgb)
            
            # Detect and extract faces
            faces, _ = self.mtcnn(pil_image, return_prob=True)
            
            if faces is not None:
                # If single face detected, make it a list
                if len(faces.shape) == 3:
                    faces = faces.unsqueeze(0)
                return faces
            else:
                return []
                
        except Exception as e:
            print(f"Error in face detection: {e}")
            return []
    
    def get_face_embedding(self, face_tensor: torch.Tensor) -> np.ndarray:
        """
        Get face embedding from a face tensor
        """
        try:
            with torch.no_grad():
                face_tensor = face_tensor.unsqueeze(0).to(self.device)
                embedding = self.resnet(face_tensor)
                # Normalize the embedding
                embedding = F.normalize(embedding, p=2, dim=1)
                return embedding.cpu().numpy().flatten()
        except Exception as e:
            print(f"Error getting face embedding: {e}")
            return None
    
    def process_image_to_embedding(self, image: np.ndarray) -> Optional[np.ndarray]:
        """
        Process a single image and return the face embedding
        """
        try:
            faces = self.detect_faces(image)
            if len(faces) > 0:
                # Use the first detected face
                embedding = self.get_face_embedding(faces[0])
                return embedding
            else:
                print("No face detected in the image")
                return None
        except Exception as e:
            print(f"Error processing image to embedding: {e}")
            return None
    
    def process_image_file(self, image_path: str) -> Optional[np.ndarray]:
        """
        Process an image file and return the face embedding
        """
        try:
            image = cv2.imread(image_path)
            if image is None:
                print(f"Could not load image: {image_path}")
                return None
            
            return self.process_image_to_embedding(image)
        except Exception as e:
            print(f"Error processing image file: {e}")
            return None
    
    def compare_embeddings(self, embedding1: np.ndarray, embedding2: np.ndarray) -> float:
        """
        Compare two face embeddings and return similarity score (cosine similarity)
        Higher score means more similar faces
        """
        try:
            # Calculate cosine similarity
            similarity = np.dot(embedding1, embedding2) / (
                np.linalg.norm(embedding1) * np.linalg.norm(embedding2)
            )
            return float(similarity)
        except Exception as e:
            print(f"Error comparing embeddings: {e}")
            return 0.0
    
    def find_best_match(self, query_embedding: np.ndarray, 
                       stored_embeddings: List[Dict], 
                       threshold: float = 0.6) -> Optional[Dict]:
        """
        Find the best match for a query embedding from stored embeddings
        Returns the best match if similarity > threshold, otherwise None
        """
        try:
            best_match = None
            best_similarity = 0.0
            
            for stored_data in stored_embeddings:
                stored_embedding = np.array(stored_data['face_embedding'])
                similarity = self.compare_embeddings(query_embedding, stored_embedding)
                
                if similarity > best_similarity and similarity > threshold:
                    best_similarity = similarity
                    best_match = {
                        **stored_data,
                        'similarity': similarity
                    }
            
            return best_match
        except Exception as e:
            print(f"Error finding best match: {e}")
            return None
    
    def embedding_to_base64(self, embedding: np.ndarray) -> str:
        """
        Convert numpy embedding to base64 string for storage
        """
        return base64.b64encode(embedding.tobytes()).decode('utf-8')
    
    def base64_to_embedding(self, base64_str: str) -> np.ndarray:
        """
        Convert base64 string back to numpy embedding
        """
        return np.frombuffer(base64.b64decode(base64_str), dtype=np.float32)
    
    def process_webcam_frame(self, frame: np.ndarray) -> Tuple[np.ndarray, List[Dict]]:
        """
        Process a webcam frame and return annotated frame with detected faces
        """
        try:
            # Detect faces
            faces = self.detect_faces(frame)
            
            # Draw bounding boxes on the frame
            annotated_frame = frame.copy()
            face_data = []
            
            if len(faces) > 0:
                # Convert PIL image to get bounding boxes
                image_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                pil_image = Image.fromarray(image_rgb)
                
                # Get bounding boxes
                boxes, _ = self.mtcnn.detect(pil_image)
                
                if boxes is not None:
                    for i, box in enumerate(boxes):
                        if i < len(faces):  # Make sure we have corresponding face tensor
                            x1, y1, x2, y2 = box.astype(int)
                            
                            # Draw bounding box
                            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                            
                            # Get embedding for this face
                            embedding = self.get_face_embedding(faces[i])
                            
                            face_data.append({
                                'bounding_box': (x1, y1, x2, y2),
                                'embedding': embedding,
                                'face_tensor': faces[i]
                            })
            
            return annotated_frame, face_data
            
        except Exception as e:
            print(f"Error processing webcam frame: {e}")
            return frame, []

class LazyFaceRecognitionSystem:
    """Lazily constructs FaceRecognitionSystem on first use."""
    def __init__(self, device=None):
        self._device = device
        self._impl: Optional[FaceRecognitionSystem] = None

    def _get(self) -> FaceRecognitionSystem:
        if self._impl is None:
            self._impl = FaceRecognitionSystem(self._device)
        return self._impl

    # Delegate methods used by routes
    def detect_faces(self, image: np.ndarray) -> List[np.ndarray]:
        return self._get().detect_faces(image)

    def get_face_embedding(self, face_tensor: torch.Tensor) -> np.ndarray:
        return self._get().get_face_embedding(face_tensor)

    def process_image_to_embedding(self, image: np.ndarray) -> Optional[np.ndarray]:
        return self._get().process_image_to_embedding(image)

    def process_image_file(self, image_path: str) -> Optional[np.ndarray]:
        return self._get().process_image_file(image_path)

    def compare_embeddings(self, embedding1: np.ndarray, embedding2: np.ndarray) -> float:
        return self._get().compare_embeddings(embedding1, embedding2)

    def find_best_match(self, query_embedding: np.ndarray, stored_embeddings: List[Dict], threshold: float = 0.6) -> Optional[Dict]:
        return self._get().find_best_match(query_embedding, stored_embeddings, threshold)

    def embedding_to_base64(self, embedding: np.ndarray) -> str:
        return self._get().embedding_to_base64(embedding)

    def base64_to_embedding(self, base64_str: str) -> np.ndarray:
        return self._get().base64_to_embedding(base64_str)

    def process_webcam_frame(self, frame: np.ndarray) -> Tuple[np.ndarray, List[Dict]]:
        return self._get().process_webcam_frame(frame)


# Global lazy instance
face_recognition_system = LazyFaceRecognitionSystem()
