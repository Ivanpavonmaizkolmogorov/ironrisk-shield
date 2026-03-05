//+------------------------------------------------------------------+
//|                                                IronRisk_Spy.mq5|
//|                                      Copyright 2026, IronRisk |
//|                                             https://ironrisk.pro |
//+------------------------------------------------------------------+
#property copyright "IronRisk"
#property link      "https://ironrisk.pro"
#property version   "2.00"
#property description "EA Sensor: envía datos crudos al Servidor IronRisk Shield. Toda la inteligencia vive en el servidor."

#import "wininet.dll"
int InternetOpenW(string sAgent, int lAccessType, string sProxyName, string sProxyBypass, int lFlags);
int InternetConnectW(int hInternet, string sServerName, int nServerPort, string sUsername, string sPassword, int lService, int lFlags, int lContext);
int HttpOpenRequestW(int hConnect, string sVerb, string sObjectName, string sVersion, string sReferer, string sAcceptTypes, int lFlags, int lContext);
bool HttpSendRequestW(int hRequest, string sHeaders, int lHeadersLength, uchar &lpOptional[], int nOptionalLength);
int InternetCloseHandle(int hInternet);
#import

#define INTERNET_OPEN_TYPE_PRECONFIG 0
#define INTERNET_SERVICE_HTTP 3
#define INTERNET_FLAG_RELOAD 0x80000000
#define INTERNET_FLAG_SECURE 0x00800000

//--- Inputs (SOLO conexión y frecuencia — el cerebro está en el servidor)
input group "Conexión API IronRisk"
input string   InpWebhookHost    = "localhost";
input int      InpWebhookPort    = 8000;
input string   InpWebhookPath    = "/api/alert";
input bool     InpUseHTTPS       = false;
input string   InpWebhookSecret  = "ironrisk_secure_token_2025";

input group "Frecuencia"
input int      InpCheckIntervalMinutes = 1;


//+------------------------------------------------------------------+
//| [OOP CLASS] CPnL (Profit and Loss Engine)                        |
//| Recibe 1 o N Magic Numbers y calcula la curva de Balance Pura    |
//+------------------------------------------------------------------+
class CPnL
  {
private:
   long              m_magics[];
   int               m_num_magics;
   double            m_current_balance;
   double            m_current_equity;
   double            m_peak_equity;
   datetime          m_peak_time;
   bool              IsMagicAllowed(long magic);

public:
                     CPnL();
                    ~CPnL();
   void              InitMagics(const long &magics[]);
   void              Calculate();
   double            GetBalance()     { return m_current_balance; }
   double            GetEquity()      { return m_current_equity; }
   double            GetPeakEquity()  { return m_peak_equity; }
   datetime          GetPeakTime()    { return m_peak_time; }
  };

CPnL::CPnL()
  {
   m_num_magics = 0;
   m_peak_equity = -999999999.0;
   m_peak_time = TimeCurrent();
  }

CPnL::~CPnL() {}

void CPnL::InitMagics(const long &magics[])
  {
   m_num_magics = ArraySize(magics);
   ArrayResize(m_magics, m_num_magics);
   for(int i=0; i<m_num_magics; i++)
      m_magics[i] = magics[i];
  }

bool CPnL::IsMagicAllowed(long magic)
  {
   for(int i=0; i<m_num_magics; i++)
      if(m_magics[i] == magic) return true;
   return false;
  }

void CPnL::Calculate()
  {
   HistorySelect(0, TimeCurrent());
   double running_balance = 0.0;
   double max_historical_balance = -999999999.0;
   datetime time_of_max = 0;
   bool has_closed_deals = false;

   int deals = HistoryDealsTotal();
   for(int d=0; d<deals; d++)
     {
      ulong deal_ticket = HistoryDealGetTicket(d);
      if(deal_ticket > 0)
        {
         long d_magic = HistoryDealGetInteger(deal_ticket, DEAL_MAGIC);
         if(IsMagicAllowed(d_magic))
           {
            double profit = HistoryDealGetDouble(deal_ticket, DEAL_PROFIT);
            double comm = HistoryDealGetDouble(deal_ticket, DEAL_COMMISSION);
            double swap = HistoryDealGetDouble(deal_ticket, DEAL_SWAP);
            running_balance += (profit + comm + swap);
            has_closed_deals = true;
            if(running_balance > max_historical_balance)
              {
               max_historical_balance = running_balance;
               time_of_max = (datetime)HistoryDealGetInteger(deal_ticket, DEAL_TIME);
              }
           }
        }
     }

   if(!has_closed_deals) 
     {
      max_historical_balance = 0.0;
      time_of_max = TimeCurrent();
     }

   m_current_balance = running_balance;

   double bot_floating_profit = 0.0;
   int positions = PositionsTotal();
   for(int p=0; p<positions; p++)
     {
      ulong pos_ticket = PositionGetTicket(p);
      if(pos_ticket > 0)
        {
         long p_magic = PositionGetInteger(POSITION_MAGIC);
         if(IsMagicAllowed(p_magic))
           {
            bot_floating_profit += PositionGetDouble(POSITION_PROFIT);
            bot_floating_profit += PositionGetDouble(POSITION_SWAP);
           }
        }
     }

   m_current_equity = m_current_balance + bot_floating_profit;

   double true_peak = max_historical_balance;
   if(m_current_equity > true_peak) 
     {
      true_peak = m_current_equity;
      time_of_max = TimeCurrent();
     }

   m_peak_equity = true_peak;
   if(time_of_max > 0) m_peak_time = time_of_max;
  }


//+------------------------------------------------------------------+
//| [OOP CLASS] CStrategy — Sensor tonto                             |
//| Solo mide y envía datos crudos. Sin lógica de alertas.           |
//+------------------------------------------------------------------+
class CStrategy
  {
private:
   long              m_identifier_magic;
   CPnL*             m_engine;
   double            m_current_dd;
   int               m_stagnation_days;

public:
                     CStrategy(const long &magics[], long identifier);
                    ~CStrategy();
   void              UpdateState();
   void              SendTelemetry(string explicit_message);
   long              GetIdentifier() { return m_identifier_magic; }
   double            GetBalance()    { return m_engine.GetBalance(); }
  };

CStrategy::CStrategy(const long &magics[], long identifier)
  {
   m_identifier_magic = identifier;
   m_current_dd = 0;
   m_stagnation_days = 0;
   m_engine = new CPnL();
   m_engine.InitMagics(magics);
  }

CStrategy::~CStrategy()
  {
   if(CheckPointer(m_engine) == POINTER_DYNAMIC)
      delete m_engine;
  }

void CStrategy::UpdateState()
  {
   m_engine.Calculate();
   double peak_eq = m_engine.GetPeakEquity();
   double curr_eq = m_engine.GetEquity();
   datetime peak_t = m_engine.GetPeakTime();

   m_current_dd = peak_eq - curr_eq;
   if(m_current_dd < 0) m_current_dd = 0;
   m_stagnation_days = (int)((TimeCurrent() - peak_t) / 86400);
  }

void CStrategy::SendTelemetry(string explicit_message)
  {
   // Payload JSON simplificado: SOLO datos crudos. El servidor decide todo.
   string json = "{";
   json += "\"magic_number\": \"" + IntegerToString(m_identifier_magic) + "\", ";
   json += "\"balance\": " + DoubleToString(m_engine.GetBalance(), 2) + ", ";
   json += "\"equity\": " + DoubleToString(m_engine.GetEquity(), 2) + ", ";
   json += "\"drawdown_money\": " + DoubleToString(m_current_dd, 2) + ", ";
   json += "\"stagnation_days\": " + IntegerToString(m_stagnation_days) + ", ";
   
   if(explicit_message != "")
       json += "\"message\": \"" + explicit_message + "\"";
   else
       json += "\"message\": null";
   json += "}";

   string headers = "Content-Type: application/json\r\n";
   headers += "X-Webhook-Secret: " + InpWebhookSecret + "\r\n";
   
   uchar postData[];
   StringToCharArray(json, postData, 0, WHOLE_ARRAY, CP_UTF8);
   int payloadSize = ArraySize(postData) - 1; 

   int hInternet = InternetOpenW("IronRiskSpy", INTERNET_OPEN_TYPE_PRECONFIG, NULL, NULL, 0);
   if(hInternet == 0) return;
   int hConnect = InternetConnectW(hInternet, InpWebhookHost, InpWebhookPort, "", "", INTERNET_SERVICE_HTTP, 0, 0);
   if(hConnect == 0) { InternetCloseHandle(hInternet); return; }
   int flags = INTERNET_FLAG_RELOAD;
   if(InpUseHTTPS) flags = flags | INTERNET_FLAG_SECURE;
   int hRequest = HttpOpenRequestW(hConnect, "POST", InpWebhookPath, "HTTP/1.1", NULL, NULL, flags, 0);
   if(hRequest == 0) { InternetCloseHandle(hConnect); InternetCloseHandle(hInternet); return; }
   bool res = HttpSendRequestW(hRequest, headers, StringLen(headers), postData, payloadSize);
   if(!res) Print("HttpSendRequestW failed.");
   InternetCloseHandle(hRequest);
   InternetCloseHandle(hConnect);
   InternetCloseHandle(hInternet);
  }


//+------------------------------------------------------------------+
//| VARIABLES GLOBALES                                               |
//+------------------------------------------------------------------+
CStrategy *Portfolio[];
int num_strategies = 0;
datetime LastTelemetryTime = 0;

//+------------------------------------------------------------------+
//| Helpers                                                          |
//+------------------------------------------------------------------+
bool ArrayContains(const long &arr[], long val)
  {
   for(int i=0; i<ArraySize(arr); i++)
      if(arr[i] == val) return true;
   return false;
  }

void AddUniqueMagic(long &arr[], long new_magic)
  {
   if(new_magic == 0) return;
   if(!ArrayContains(arr, new_magic))
     {
      int size = ArraySize(arr);
      ArrayResize(arr, size + 1);
      arr[size] = new_magic;
     }
  }

//+------------------------------------------------------------------+
//| Expert initialization function                                   |
//+------------------------------------------------------------------+
int OnInit()
  {
   long all_algo_magics[];
   HistorySelect(0, TimeCurrent());

   int deals = HistoryDealsTotal();
   for(int d=0; d<deals; d++)
     {
      ulong ticket = HistoryDealGetTicket(d);
      if(ticket > 0)
        {
         long magic = HistoryDealGetInteger(ticket, DEAL_MAGIC);
         AddUniqueMagic(all_algo_magics, magic);
        }
     }

   int positions = PositionsTotal();
   for(int p=0; p<positions; p++)
     {
      ulong ticket = PositionGetTicket(p);
      if(ticket > 0)
        {
         long magic = PositionGetInteger(POSITION_MAGIC);
         AddUniqueMagic(all_algo_magics, magic);
        }
     }

   int num_bots = ArraySize(all_algo_magics);
   int total_entities = num_bots + 1;
   if(num_bots > 1) total_entities += 1;

   ArrayResize(Portfolio, total_entities);
   num_strategies = 0;

   for(int i=0; i<num_bots; i++)
     {
      long magic = all_algo_magics[i];
      long individual_array[1];
      individual_array[0] = magic;
      Portfolio[num_strategies] = new CStrategy(individual_array, magic);
      num_strategies++;
     }

   if(num_bots > 1)
     {
      Portfolio[num_strategies] = new CStrategy(all_algo_magics, -1);
      num_strategies++;
     }

   long manual_array[1] = {0};
   Portfolio[num_strategies] = new CStrategy(manual_array, 0);
   num_strategies++;

   EventSetTimer(10);
   LastTelemetryTime = 0;
   Print("IronRisk Spy v2.0 Sensor. Estrategias: ", num_strategies, " (", num_bots, " bots detectados).");

   for(int i=0; i<num_strategies; i++)
     {
      Portfolio[i].UpdateState();
      if(i == num_strategies - 1)
         Portfolio[i].SendTelemetry("INICIO");
      else
         Portfolio[i].SendTelemetry("");
     }

   return(INIT_SUCCEEDED);
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
   for(int i=0; i<num_strategies; i++)
      if(CheckPointer(Portfolio[i]) == POINTER_DYNAMIC)
         delete Portfolio[i];
  }

void OnTick() { }

void OnTimer()
  {
   datetime currentTime = TimeCurrent();
   if(currentTime - LastTelemetryTime < InpCheckIntervalMinutes * 60)
      return;

   LastTelemetryTime = currentTime;

   for(int i=0; i<num_strategies; i++)
     {
      Portfolio[i].UpdateState();
      Portfolio[i].SendTelemetry("");
     }
  }
