import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';

const resources = {
  en: {
    translation: {
      appName: 'RootFix',
      tagline: 'Fix the root, not the ticket.',
      govPortal: 'Bhopal District Public Grievance Root-Cause Intelligence',
      nav: {
        overview: 'Overview',
        explorer: 'Root-Cause Explorer',
        hotspot: 'Hotspot Map',
        compare: 'Compare Blocks',
        repeats: 'Repeat Complaints',
        recommendations: 'Recommendations',
        interventions: 'Intervention Tracker',
        alerts: 'Alerts',
        upload: 'Upload Data & Voice',
        shadow: 'Shadow Mode',
        evaluation: 'Evaluation',
        audit: 'Audit Log',
        safety: 'Safety',
      },
      kpi: {
        total: 'Total Complaints',
        repeatRate: 'Repeat Complaint Rate',
        hotspots: 'Active Hotspots',
        actionsClosed: 'Interventions Logged',
      },
      demoStoryTitle: 'Featured Impact Story: Kolar Block Water Pipeline (Bhopal)',
      demoStoryBody:
        'In Kolar block (Bhopal), 40 water complaints were filed in 3 months. RootFix clustered the multilingual complaints, identified a corroded main pipeline valve as the root cause, an officer logged a replacement on 2026-09-01, and complaints dropped to just 4 in the next 3 months.',
      privacyTitle: 'Privacy Layer: Automatic PII Redaction (Before → After)',
      accept: 'Accept',
      reject: 'Reject',
      accepted: 'Accepted',
      rejected: 'Rejected',
      pending: 'Pending',
      syntheticBadge: 'Synthetic Bhopal Demo Dataset (~1,500 Records)',
      loginTitle: 'Officer & Admin Sign In',
      loginSubtitle: 'Sign in with your assigned department credentials to access RootFix.',
      username: 'Username',
      password: 'Password',
      signIn: 'Sign In',
      logout: 'Logout',
    },
  },
  hi: {
    translation: {
      appName: 'रूटफिक्स (RootFix)',
      tagline: 'टिकट नहीं, जड़ को ठीक करें।',
      govPortal: 'भोपाल जिला जन-शिकायत मूल कारण विश्लेषण पोर्टल',
      nav: {
        overview: 'अवलोकन (Overview)',
        explorer: 'मूल-कारण खोजक',
        hotspot: 'हॉटस्पॉट मानचित्र',
        compare: 'ब्लॉक तुलना',
        repeats: 'दोहराई गई शिकायतें',
        recommendations: 'अधिकारी सुझाव',
        interventions: 'हस्तक्षेप ट्रैकर',
        alerts: 'चेतावनियाँ (Alerts)',
        upload: 'डेटा अपलोड व आवाज़',
        shadow: 'शैडो मोड सिम्युलेटर',
        evaluation: 'मॉडल मूल्यांकन',
        audit: 'ऑडिट लॉग',
        safety: 'सुरक्षा और नियम',
      },
      kpi: {
        total: 'कुल शिकायतें',
        repeatRate: 'दोहराव दर (Repeat Rate)',
        hotspots: 'सक्रिय हॉटस्पॉट',
        actionsClosed: 'दर्ज की गई कार्रवाइयाँ',
      },
      demoStoryTitle: 'प्रमुख प्रभाव उदाहरण: कोलार ब्लॉक जल पाइपलाइन (भोपाल)',
      demoStoryBody:
        'कोलार ब्लॉक (भोपाल) में 3 महीने में पानी की 40 शिकायतें आईं। RootFix ने बहुभाषी शिकायतों को समूहित कर जर्जर मुख्य वाल्व को मूल कारण पाया। अधिकारी द्वारा 2026-09-01 को सुधार दर्ज करने के बाद अगले 3 महीनों में शिकायतें घटकर मात्र 4 रह गईं।',
      privacyTitle: 'गोपनीयता परत: स्वचालित PII रेडैक्शन (पहले → बाद में)',
      accept: 'स्वीकार करें',
      reject: 'अस्वीकार करें',
      accepted: 'स्वीकृत',
      rejected: 'अस्वीकृत',
      pending: 'लंबित',
      syntheticBadge: 'सिंथेटिक भोपाल डेमो डेटासेट (~1,500 शिकायतें)',
      loginTitle: 'अधिकारी एवं एडमिन लॉगिन',
      loginSubtitle: 'RootFix का उपयोग करने के लिए अपने विभागीय क्रेडेंशियल से लॉगिन करें।',
      username: 'यूज़रनेम',
      password: 'पासवर्ड',
      signIn: 'लॉगिन करें',
      logout: 'लॉगआउट',
    },
  },
};

i18n.use(initReactI18next).init({
  resources,
  lng: 'en',
  fallbackLng: 'en',
  interpolation: { escapeValue: false },
});

export default i18n;
