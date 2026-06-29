export type UserRole = "farmer" | "extension_officer" | "admin";

export type FarmSizeUnit = "acres" | "hectares";

export type ActivityStatus = "completed" | "pending" | "failed";

export type FarmInfo = {
  name: string;
  size: number;
  sizeUnit: FarmSizeUnit;
  treeCount: number;
  location: string;
  gpsCoordinates: string;
};

export type NotificationPreferences = {
  email: boolean;
  diseaseAlerts: boolean;
  predictionReports: boolean;
  systemUpdates: boolean;
  sms: boolean;
};

export type UserProfile = {
  id: string;
  name: string;
  email: string;
  phone: string;
  region: string;
  district: string;
  role: UserRole;
  avatarUrl: string | null;
  farm: FarmInfo;
  notifications: NotificationPreferences;
  lastPasswordChange: string;
  createdAt: string;
  isActive: boolean;
};

export type ActivityLogEntry = {
  id: string;
  date: string;
  activity: string;
  status: ActivityStatus;
};

export type AccountStatistics = {
  totalScans: number;
  healthyLeaves: number;
  diseasesDetected: number;
  lastScanDate: string | null;
};

export const USER_ROLE_LABELS: Record<UserRole, string> = {
  farmer: "Farmer",
  extension_officer: "Extension Officer",
  admin: "Admin",
};

export const GHANA_REGIONS = [
  "Ahafo",
  "Ashanti",
  "Bono",
  "Bono East",
  "Central",
  "Eastern",
  "Greater Accra",
  "North East",
  "Northern",
  "Oti",
  "Savannah",
  "Upper East",
  "Upper West",
  "Volta",
  "Western",
  "Western North",
] as const;

export type GhanaRegion = (typeof GHANA_REGIONS)[number];

export const GHANA_DISTRICTS_BY_REGION = {
  Ahafo: [
    "Asunafo South",
    "Asunafo North Municipal",
    "Asutifi South",
    "Asutifi North",
    "Tano South Municipal",
    "Tano North Municipal",
  ],
  Ashanti: [
    "Adansi South",
    "Adansi North",
    "Adansi Asokwa",
    "Bekwai Municipal",
    "Akrofuom",
    "Obuasi Municipal",
    "Obuasi East",
    "Amansie Central",
    "Amansie West",
    "Amansie South",
    "Ahafo Ano Southwest",
    "Ahafo Ano Southeast",
    "Ahafo Ano North Municipal",
    "Atwima Mponua",
    "Atwima Nwabiagya South Municipal",
    "Atwima Kwanwoma",
    "Atwima Nwabiagya North",
    "Kumasi Metropolitan",
    "Kwadaso Municipal",
    "Tafo Municipal",
    "Suame Municipal",
    "Bosomtwe",
    "Asokwa Municipal",
    "Oforikrom Municipal",
    "Asokore Mampong Municipal",
    "Kwabre East Municipal",
    "Juaben Municipal",
    "Ejisu Municipal",
    "Sekyere East",
    "Sekyere Kumawu",
    "Sekyere Afram Plains",
    "Sekyere Central",
    "Sekyere South",
    "Asante Akim South Municipal",
    "Asante Akim Central Municipal",
    "Asante Akim North Municipal",
    "Bosome Freho",
    "Mampong Municipal",
    "Ejura Sekyedumase Municipal",
    "Afigya Kwabre South",
    "Afigya Kwabre North",
    "Offinso Municipal",
    "Offinso North",
  ],
  Bono: [
    "Sunyani East Municipal",
    "Sunyani West Municipal",
    "Berekum East Municipal",
    "Berekum West",
    "Dormaa West",
    "Dormaa Central Municipal",
    "Dormaa East",
    "Jaman South Municipal",
    "Jaman North",
    "Banda",
    "Tain",
    "Wenchi Municipal",
  ],
  "Bono East": [
    "Techiman Municipal",
    "Techiman North",
    "Kintampo North Municipal",
    "Kintampo South",
    "Nkoranza North",
    "Nkoranza South Municipal",
    "Atebubu-Amantin Municipal",
    "Pru West",
    "Pru East",
    "Sene West",
    "Sene East",
  ],
  Central: [
    "Komenda Edina Eguafo Abrem Municipal",
    "Cape Coast Metropolitan",
    "Mfantsiman Municipal",
    "Ekumfi",
    "Ajumako-Enyan-Esiam",
    "Gomoa West",
    "Gomoa Central",
    "Gomoa East",
    "Effutu Municipal",
    "Awutu Senya West",
    "Awutu Senya East Municipal",
    "Agona West Municipal",
    "Agona East",
    "Asikuma Odoben Brakwa",
    "Abura-Asebu-Kwamankese",
    "Assin Central Municipal",
    "Assin North",
    "Assin South",
    "Twifo Ati Morkwa",
    "Twifo Hemang Lower Denkyira",
    "Upper Denkyira East Municipal",
    "Upper Denkyira West",
  ],
  Eastern: [
    "Asuogyaman",
    "Lower Manya Krobo Municipal",
    "Upper Manya Krobo",
    "Yilo Krobo Municipal",
    "New Juaben South Municipal",
    "New Juaben North Municipal",
    "Akwapim North Municipal",
    "Okere",
    "Akuapem South",
    "Nsawam/Adoagyiri Municipal",
    "Suhum Municipal",
    "Ayensuano",
    "West Akim Municipal",
    "Upper West Akim",
    "Birim Central Municipal",
    "Asene Manso Akroso",
    "Birim South",
    "Achiase",
    "Akyemansa",
    "Kwaebibirem Municipal",
    "Denkyembuo",
    "Birim North",
    "Abuakwa South Municipal",
    "Abuakwa North Municipal",
    "Atiwa West",
    "Atiwa East",
    "Fanteakwa North",
    "Fanteakwa South",
    "Kwahu West Municipal",
    "Kwahu South Municipal",
    "Kwahu East",
    "Afram Plains North",
    "Afram Plains South",
  ],
  "Greater Accra": [
    "Ga South Municipal",
    "Weija/Gbawe Municipal",
    "Ga Central Municipal",
    "Ga North Municipal",
    "Ga West Municipal",
    "Ga East Municipal",
    "La Nkwantanang/Madina Municipal",
    "Ayawaso East Municipal",
    "Ayawaso North Municipal",
    "Ayawaso Central Municipal",
    "Ayawaso West Municipal",
    "Accra Metropolitan",
    "Okaikwei North Municipal",
    "Ablekuma North Municipal",
    "Ablekuma Central Municipal",
    "Ablekuma West Municipal",
    "Korle Klottey Municipal",
    "La Dade-Kotopon Municipal",
    "Ledzokuku Municipal",
    "Krowor Municipal",
    "Tema Metropolitan",
    "Tema West Municipal",
    "Kpone Katamanso Municipal",
    "Ashaiman Municipal",
    "Adentan Municipal",
    "Shai-Osudoku",
    "Ningo-Prampram Municipal",
    "Ada West",
    "Ada East",
  ],
  "North East": [
    "West Mamprugu Municipal",
    "Mamprugu-Moagduri",
    "East Mamprusi Municipal",
    "Bunkpurugu-Nakpanduri",
    "Yunyoo-Nasuan",
    "Chereponi",
  ],
  Northern: [
    "Kpandai",
    "Nanumba North Municipal",
    "Nanumba South",
    "Zabzugu",
    "Tatale/Sanguli",
    "Yendi Municipal",
    "Mion",
    "Saboba",
    "Gushegu Municipal",
    "Karaga",
    "Savelugu Municipal",
    "Nanton",
    "Tamale Metropolitan",
    "Sagnarigu Municipal",
    "Tolon",
    "Kumbungu",
  ],
  Oti: [
    "Jasikan Municipal",
    "Kadjebi",
    "Nkwanta South Municipal",
    "Nkwanta North",
    "Biakoye",
    "Krachi East Municipal",
    "Krachi West Municipal",
    "Krachi-Nchumuru",
    "Guan",
  ],
  Savannah: [
    "Bole",
    "Sawla-Tuna-Kalba",
    "West Gonja Municipal",
    "North Gonja",
    "Central Gonja",
    "East Gonja Municipal",
    "North East Gonja",
  ],
  "Upper East": [
    "Builsa South",
    "Builsa North Municipal",
    "Kassena-Nankana Municipal",
    "Kassena-Nankana West",
    "Bolgatanga Municipal",
    "Bolgatanga East",
    "Bongo",
    "Talensi",
    "Nabdam",
    "Bawku West",
    "Bawku Municipal",
    "Pusiga",
    "Garu",
    "Tempane",
    "Binduri",
  ],
  "Upper West": [
    "Wa Municipal",
    "Wa West",
    "Nadowli-Kaleo",
    "Daffiama-Bussie-Issa",
    "Jirapa Municipal",
    "Lambussie",
    "Lawra Municipal",
    "Nandom",
    "Wa East",
    "Sissala West",
    "Sissala East Municipal",
  ],
  Volta: [
    "Keta Municipal",
    "Anloga",
    "Ketu South Municipal",
    "Ketu North Municipal",
    "Akatsi South",
    "Akatsi North",
    "South Tongu",
    "Central Tongu",
    "North Tongu",
    "Adaklu",
    "Agotime-Ziope",
    "Ho Municipal",
    "Ho West",
    "South Dayi",
    "Kpando Municipal",
    "North Dayi",
    "Hohoe Municipal",
    "Afadjato South",
  ],
  Western: [
    "Jomoro Municipal",
    "Ellembelle",
    "Nzema East Municipal",
    "Ahanta West Municipal",
    "Sekondi Takoradi Metropolitan",
    "Effia-Kwesimintsim Municipal",
    "Shama",
    "Wassa East",
    "Mpohor",
    "Tarkwa Nsuaem Municipal",
    "Prestea Huni-Valley Municipal",
    "Amenfi East Municipal",
    "Amenfi Central",
    "Amenfi West Municipal",
  ],
  "Western North": [
    "Aowin Municipal",
    "Suaman",
    "Bibiani-Anhwiaso-Bekwai Municipal",
    "Sefwi Wiawso Municipal",
    "Sefwi Akontombra",
    "Juaboso",
    "Bodi",
    "Bia West",
    "Bia East",
  ],
} as const satisfies Record<GhanaRegion, readonly string[]>;

export function getDistrictsForRegion(region: string): readonly string[] {
  return GHANA_DISTRICTS_BY_REGION[region as GhanaRegion] ?? [];
}
