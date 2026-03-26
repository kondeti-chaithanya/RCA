import { initializeApp } from "firebase/app";
import { getAuth, GoogleAuthProvider } from "firebase/auth";
import { getAnalytics } from "firebase/analytics";

const firebaseConfig = {
    apiKey: "AIzaSyCOJ6yriGUHJ3yrhcFx-uv_MIyit63ptyE",
    authDomain: "rootcauseanalysis-12d55.firebaseapp.com",
    projectId: "rootcauseanalysis-12d55",
    storageBucket: "rootcauseanalysis-12d55.firebasestorage.app",
    messagingSenderId: "432264049615",
    appId: "1:432264049615:web:11ee2f02fa6e73151818ba",
    measurementId: "G-SWNLXM8E7G"
};

// Initialize Firebase
const app = initializeApp(firebaseConfig);
const auth = getAuth(app);
const googleProvider = new GoogleAuthProvider();

export { auth, googleProvider };
