INFOSYS SPRINGBOARD  |  VIRTUAL INTERNSHIP

WORTHIT AI

AI-Based Startup Idea Validator

Project Technical Documentation

| Project | WorthIt AI – AI-Based Startup Idea Validator |
| --- | --- |
| Document purpose | System design, agent responsibilities, data flow and frontend implementation |
| Current scope | Milestone 1 – Frontend prototype and planned web-search foundation |
| Document date | 19 November 2026 |

| DOCUMENT SCOPE  This document retains the proposed system architecture and multi-agent responsibilities while aligning implementation statements with the supplied WorthIt AI frontend ZIP. Features not present in that source are explicitly identified as planned or pending integration. |
| --- |

# Document Overview

This document describes the purpose, proposed architecture, specialised AI agents, data flow, frontend–backend interface and current implementation status of WorthIt AI. It is intended for technical review and project-progress discussion during the Infosys Springboard Virtual Internship.

## Contents

1. Overall System Design

2. Agents and Their Responsibilities

3. Data Flow Between Components

4. Frontend–Backend Connection

5. Frontend Implementation Based on the Submitted ZIP

6. Current Implementation Status and Scope

7. Planned Development Roadmap

8. Conclusion

Appendix A. Example API Payloads

Appendix B. Technical Notes and Verification Boundaries

| IMPLEMENTATION STATUS KEY  Implemented in the supplied frontend = directly visible in the ZIP source. Prototype/demo = UI behaviour or data is simulated locally. Planned = part of the proposed system but not implemented in the supplied frontend. Backend status must be verified against the separate backend repository before claiming completion. |
| --- |

# 1. Overall System Design

## 1.1 Introduction

WorthIt AI is a web-based application designed to help entrepreneurs evaluate and explore startup ideas through market research, competitor discovery and AI-assisted insights. The application is intended to make early-stage idea exploration more accessible to first-time founders, students and individuals who may not have prior business experience.

The proposed complete system follows a client–server architecture. The frontend provides the user interface for submitting and reviewing a startup idea. A Python-based backend, developed using FastAPI, is planned to receive requests, validate input and coordinate the Web Search Agent. The Web Search Agent is intended to use the Tavily Search API to retrieve relevant information from the internet.

In later development stages, specialised AI agents will analyse the collected information and contribute to a comprehensive startup validation report. The supplied ZIP contains the React-based frontend prototype; it does not contain the FastAPI backend or a live Tavily integration.

## 1.2 System Architecture

The proposed system is organised into the following layers:

### 1.2.1 Presentation Layer (Frontend)

The submitted frontend is implemented using React 18, JavaScript, Vite and CSS. React Router is used for page navigation, and Lucide React provides interface icons. The frontend is responsible for:

Providing a web interface through which users can understand the service and submit startup ideas.

Collecting idea details through quick or guided form inputs and performing client-side validation.

Passing submitted idea information between the frontend screens using shared React context state.

Presenting an idea-understanding/review screen where selected extracted fields can be edited in the prototype.

Displaying a market-research dashboard with research overview, sample market insights, existing-solution cards, qualitative signals, follow-up questions and a future milestone roadmap.

Providing responsive navigation and layouts for desktop and mobile-sized screens.

### 1.2.2 Application Layer (Backend)

The planned backend is developed using Python and FastAPI. It will act as the interface between the frontend and the AI-agent layer. Its responsibilities are:

Receive HTTP requests from the frontend and validate incoming data.

Accept the startup idea and forward it to the Agent Coordinator.

Invoke the Web Search Agent and manage the search request lifecycle.

Process and normalise the results returned by the external search API.

Return structured JSON responses to the frontend.

Handle validation errors, API failures, rate limits and network exceptions.

Implementation note: No FastAPI application, backend endpoint or frontend Fetch API request is present in the supplied frontend ZIP. The backend responsibilities above describe the proposed system, not verified functionality in that archive.

### 1.2.3 AI Agent Layer

The proposed AI Agent Layer contains specialised agents that perform distinct tasks:

Web Search Agent – retrieves relevant market, industry and competitor information using Tavily.

Market Research Agent – analyses industry trends, market segments and potential opportunities (future enhancement).

Competitor Analysis Agent – identifies and compares direct and indirect competitors (future enhancement).

Customer Demand Agent – examines customer needs, problems and demand indicators (future enhancement).

Final Validation Agent – combines agent findings into a structured startup validation report (future enhancement).

Agent Coordinator (Orchestrator) – manages the sequence of agent execution and the exchange of information.

### 1.2.4 External API Layer

The Tavily Search API is proposed as the external service used by the Web Search Agent to retrieve relevant web information. An LLM API may be integrated in a later stage to support idea extraction, reasoning, specialised analysis and report generation. API credentials must be stored securely on the backend and must not be exposed in frontend source code.

### 1.2.5 Data Storage Layer

A persistent database such as PostgreSQL or MySQL may be integrated in a future stage. It can store submitted startup ideas, research requests, retrieved source metadata, agent outputs and generated validation reports. Persistent database storage is not implemented in the supplied frontend ZIP.

### 1.2.6 High-Level Architecture

| Layer / Component | Technology or service | Primary responsibility | Current status in supplied ZIP |
| --- | --- | --- | --- |
| Presentation layer | React 18, JavaScript, Vite, CSS, React Router | Idea submission, review screens and research dashboard | Frontend prototype present |
| Application layer | Python, FastAPI | REST endpoints, validation and orchestration entry point | Not included |
| Agent coordinator | Python functions initially; framework optional later | Coordinates agents and passes outputs | Planned |
| Web Search Agent | Python, Tavily Search API | Retrieve web search results and source links | Planned; UI uses simulated data |
| Analysis agents | LLM/API integration as selected | Market, competitor and customer-demand analysis | Future development |
| Data storage | PostgreSQL or MySQL (proposed) | Persist ideas, research and reports | Future development |

## 1.3 Working Principle

The intended end-to-end workflow is as follows:

The user enters a startup idea through the WorthIt AI frontend.

The frontend performs basic input validation and prepares the submitted information.

The frontend sends the idea to the backend through an HTTP POST request.

FastAPI receives and validates the request.

The backend passes the idea to the Agent Coordinator.

The Agent Coordinator invokes the Web Search Agent.

The Web Search Agent prepares relevant search queries and sends them to the Tavily Search API.

Tavily returns relevant search results, including titles, URLs and available content snippets.

The Web Search Agent and backend organise the returned information into a structured response.

The backend returns JSON data to the frontend.

The frontend displays the research information and source links to the user.

In future stages, additional agents analyse the collected information and the Final Validation Agent generates a comprehensive report.

| CURRENT PROTOTYPE BEHAVIOUR  The supplied frontend demonstrates the screens and navigation for idea submission, review and research results. The extraction animation and market-research content are driven by local sample data. The actual backend request and Tavily search steps in the workflow above are proposed integrations, not live operations in the ZIP. |
| --- |

## 1.4 Architectural Approach

The application follows a modular, layered client–server architecture. Each component has a clearly defined responsibility, allowing the frontend, backend, search integration and specialised agents to be developed and tested independently. The initial implementation is incremental: the frontend prototype establishes the user journey, while the first backend milestone is intended to establish a working Web Search Agent integrated with Tavily. Additional agents and persistent storage can be added without redesigning the entire application.

# 2. Agents and Their Responsibilities

## 2.1 Introduction

WorthIt AI is designed around a specialised multi-agent architecture. Each agent focuses on one aspect of startup idea evaluation. The agents collect, process and share information so that the system can progressively build a broader understanding of a proposed business idea.

The proposed system includes a Web Search Agent, Market Research Agent, Competitor Analysis Agent, Customer Demand Agent and Final Validation Agent. An Agent Coordinator manages the workflow and communication between these components. The initial milestone focuses on establishing the Web Search Agent foundation; the remaining agents are planned for subsequent milestones.

## 2.2 Web Search Agent

Purpose: Retrieve relevant and up-to-date information from the internet based on the startup idea submitted by the user.

Responsibilities:

Receives the startup idea from the backend/Agent Coordinator.

Generates relevant search queries based on the submitted idea.

Integrates with the Tavily Search API to perform web searches.

Retrieves information about similar products, existing businesses, competitors and industry developments.

Collects search-result titles, descriptions/content snippets and source URLs.

Organises the retrieved information into a structured format and returns it to the backend.

Input: Startup idea submitted by the user.

Output: Structured web search results containing titles, descriptions/content and source links.

Technology: Python and Tavily Search API.

Implementation status: Planned for Milestone 1; not implemented in the supplied frontend ZIP.

## 2.3 Market Research Agent

Purpose: Analyse the market potential and business opportunities associated with the submitted startup idea.

Responsibilities:

Identifies the relevant industry and market segment.

Studies market trends and industry developments.

Identifies potential target markets and customer segments.

Examines available market-demand indicators.

Identifies emerging opportunities within the relevant industry.

Evaluates the market relevance of the proposed idea.

Input: Startup idea and relevant information collected by the Web Search Agent.

Output: Market research summary, industry insights and potential opportunities.

Technology: To be selected during implementation; may use an LLM with retrieved research context.

Implementation status: Planned for future development.

## 2.4 Competitor Analysis Agent

Purpose: Identify and analyse existing competitors offering similar products or services.

Responsibilities:

Identifies direct and indirect competitors.

Collects information about existing products and services.

Examines competitor features, offerings and business models.

Compares competing solutions.

Identifies competitor strengths and weaknesses based on available evidence.

Finds potential gaps and opportunities for product differentiation.

Input: Startup idea and relevant competitor information retrieved through web searches.

Output: Competitor analysis report, comparison insights and differentiation opportunities.

Technology: To be selected during implementation; uses information supplied by the search layer.

Implementation status: Planned for future development.

## 2.5 Customer Demand Agent

Purpose: Understand the needs, problems and expectations of potential customers related to the proposed startup idea.

Responsibilities:

Identifies potential customer segments.

Analyses customer problems and pain points.

Examines relevant customer discussions, reviews and feedback where available.

Identifies possible demand signals for the proposed solution.

Evaluates whether the startup idea addresses an actual customer problem.

Provides insights into customer needs and expectations.

Input: Startup idea and relevant customer-related information.

Output: Target customer profile, customer insights and demand analysis.

Technology: To be selected during implementation; may use LLM-based analysis of retrieved information.

Implementation status: Planned for future development.

## 2.6 Final Validation Agent

Purpose: Evaluate the overall potential of the startup idea by combining findings generated by the specialised agents.

Responsibilities:

Collects and consolidates outputs from the specialised agents.

Evaluates identified market opportunities.

Reviews competitor analysis and customer-demand findings.

Examines strengths, weaknesses, risks and opportunities in the available evidence.

Identifies potential business risks and opportunities.

Generates recommendations for improving the startup idea.

Produces a structured startup validation report.

Input: Market research, competitor analysis, customer-demand insights and relevant web search results.

Output: Comprehensive startup validation report containing analysis, findings and recommendations.

Technology: To be selected during implementation; expected to use an LLM-based synthesis workflow.

Implementation status: Planned for future development.

## 2.7 Agent Coordinator (Orchestrator)

Purpose: Manage and coordinate the workflow and communication between the different agents.

Responsibilities:

Receives the startup idea from the backend.

Initiates the appropriate agents based on the validation workflow.

Passes relevant information between agents.

Collects and organises outputs generated by individual agents.

Coordinates the final validation process.

Handles execution errors and unsuccessful API responses.

Ensures that organised results are returned to the backend.

Input: User-submitted startup idea and agent execution results.

Output: Organised agent outputs ready for further analysis and report generation.

Implementation approach: Initially, coordination logic will be handled through Python backend functions. An agent orchestration framework may be integrated in a future stage.

Implementation status: Planned.

## 2.8 Agent Collaboration Workflow

The proposed agents collaborate through the following workflow:

The user submits a startup idea through the frontend interface.

The backend receives the submitted idea and passes it to the Agent Coordinator.

The Web Search Agent generates relevant queries and retrieves information using the Tavily Search API.

The retrieved information is organised and made available for further analysis.

The Market Research Agent analyses industry trends, market segments and potential opportunities.

The Competitor Analysis Agent identifies existing competitors and evaluates their products and services.

The Customer Demand Agent examines customer problems, needs and possible demand signals.

The Final Validation Agent combines the findings from the specialised agents.

The system generates a comprehensive startup validation report with insights and recommendations.

The backend returns the generated results to the frontend for display.

## 2.9 Implementation Scope

The complete system is designed to support multiple specialised AI agents working together to evaluate startup ideas. The initial development milestone focuses on establishing the foundation of the system through a Python-based Web Search Agent integrated with the Tavily Search API. The remaining specialised agents, advanced agent coordination and comprehensive startup validation functionality will be developed in subsequent stages.

The submitted ZIP is the frontend prototype for this project. It demonstrates the intended user journey and sample result presentation, but it does not include the Python backend, Tavily integration or the specialised analysis agents.

# 3. Data Flow Between Components

## 3.1 Introduction

Data flow describes how information is transferred and processed between the components of WorthIt AI. In the proposed live system, the user submits a startup idea through the frontend, the backend processes the request, and the Web Search Agent retrieves relevant information using the Tavily Search API. The processed results are returned to the frontend and displayed to the user.

In future development stages, retrieved information will also be shared among specialised AI agents for detailed market research, competitor analysis, customer-demand analysis and final validation.

## 3.2 Data Flow Process

### Step 1: User Input

The process begins when a founder enters a startup idea through the web application interface. The frontend supports idea details such as an idea name, description, industry, problem, proposed solution and target audience, depending on the selected input mode.

### Step 2: Frontend Processing

The React frontend captures the submitted values, performs client-side validation and maintains the idea information in shared application state. In the planned live integration, the frontend will prepare the request as JSON and send it to the backend through an HTTP POST request.

### Step 3: Backend Request Handling

The Python FastAPI backend receives the request, validates the submitted data using a request model and forwards the startup idea to the Agent Coordinator. This backend stage is planned and is not included in the supplied frontend ZIP.

### Step 4: Web Search Agent Execution

The Agent Coordinator invokes the Web Search Agent. The agent processes the submitted idea and prepares relevant search queries to identify similar products, existing competitors and market-related information.

### Step 5: External API Communication

The Web Search Agent communicates with the Tavily Search API using the prepared search queries and the backend-held API credential.

### Step 6: Search Results Retrieval

Tavily returns search results containing relevant information such as result titles, website URLs, content snippets and other available metadata.

### Step 7: Result Processing

The Web Search Agent processes and organises the retrieved information into a structured format. The processed results are passed back to the Agent Coordinator and then to the backend.

### Step 8: Backend Response Generation

The backend prepares a JSON response containing the submitted idea, search results and relevant source links. It returns the response through the REST API.

### Step 9: Frontend Result Display

The frontend receives the JSON response and dynamically displays the retrieved research information. The current prototype already contains a research dashboard layout, but it currently displays local sample data rather than a live API response.

## 3.3 Data Flow Between AI Agents

In the proposed complete system, the retrieved information will be shared among specialised AI agents for further analysis:

The Web Search Agent retrieves relevant information using the Tavily Search API.

The Agent Coordinator collects and organises the retrieved information.

The Market Research Agent analyses market trends, industry developments and potential opportunities.

The Competitor Analysis Agent identifies existing competitors and compares their products and services.

The Customer Demand Agent analyses customer problems, needs and demand indicators.

The Final Validation Agent collects the outputs from the specialised agents.

The Final Validation Agent generates a comprehensive startup validation report containing findings and recommendations.

## 3.4 Data Exchange Format

The planned frontend–backend communication uses REST APIs and JSON. The following examples illustrate the proposed contract; they are not evidence of a currently running endpoint.

### Example Request

{  "idea": "AI-powered personalised learning platform for college students"}

### Example Response

{  "status": "success",  "idea": "AI-powered personalised learning platform for college students",  "results": [    {      "title": "Example Education Platform",      "url": "https://example.com",      "content": "Information about an existing education platform"    }  ]}

The actual response will contain results retrieved through the Tavily Search API. The precise schema should be finalised jointly between the frontend and backend implementations.

## 3.5 Error Handling in Data Flow

The system should handle errors that may occur during request processing and external API communication. The following situations will be considered:

Empty or invalid startup idea submissions.

Backend request-processing or validation errors.

Tavily API authentication failures.

API rate-limit responses.

Network connectivity issues or request timeouts.

Empty, irrelevant or unavailable search results.

Unexpected response formats or agent execution failures.

The backend should return appropriate HTTP status codes and a consistent JSON error structure. The frontend should display meaningful messages and allow the user to retry where appropriate.

## 3.6 Future Data Flow Enhancements

In subsequent development stages, the data flow will be extended to support communication between multiple specialised AI agents. The Market Research Agent, Competitor Analysis Agent and Customer Demand Agent will analyse information retrieved through the Web Search Agent. Their findings will be consolidated by the Final Validation Agent to generate a comprehensive startup validation report. A database may also be integrated to store submitted startup ideas, research history and generated reports.

## 3.7 Summary

The proposed data flow establishes communication between the frontend, backend, Web Search Agent and Tavily Search API. Milestone 1 is intended to establish a working end-to-end workflow that accepts a startup idea, retrieves real-world search information and displays the results through the frontend. The architecture is designed to support additional AI agents and advanced validation capabilities in future stages.

# 4. Frontend–Backend Connection

## 4.1 Introduction

The frontend and backend are intended to communicate through REST APIs to exchange information and process user requests. The frontend provides an interface for users to submit startup ideas, while the backend handles request processing, input validation and communication with the Web Search Agent.

The planned backend uses Python FastAPI to expose API endpoints, while the frontend will use the JavaScript Fetch API to send HTTP requests. JSON is the standard data exchange format.

## 4.2 Frontend Architecture

The actual frontend in the supplied ZIP is built with React 18, JavaScript, Vite and CSS. It uses React Router for navigation and React Context for sharing the submitted idea across pages. Its responsibilities and current behaviour include:

Providing a home page that introduces WorthIt AI and explains the three-step user journey.

Collecting startup idea details through the submission interface, with quick and guided input modes.

Performing client-side validation, including checks on description length and required guided-form fields.

Maintaining idea information in a shared React context while the user moves through the prototype.

Displaying an idea extraction/review page with editable fields for the idea details.

Displaying a market research results dashboard containing an overview, market-related insight cards, existing-solution cards, qualitative research signals, a plain-English interpretation, questions to explore, a future milestone roadmap and research-quality information.

Showing loading states, prototype notices and explanatory messages where content is simulated.

Providing responsive navigation, including a mobile hamburger menu.

| FRONTEND INTEGRATION STATUS  The supplied frontend source does not currently call a backend endpoint. The screens use local React state and imported sample data. The Fetch API connection described in this section is the planned integration. |
| --- |

## 4.3 Backend Architecture

The planned backend is developed using Python and FastAPI. Its responsibilities are:

Receive HTTP requests from the frontend.

Validate incoming data using request models.

Process submitted startup ideas.

Invoke the Agent Coordinator and Web Search Agent.

Handle communication with the Tavily Search API through the agent.

Process and normalise retrieved search results.

Return structured JSON responses to the frontend.

Handle API errors, request failures, timeouts and rate limits.

## 4.4 API Communication

The primary endpoint proposed for Milestone 1 is:

| API property | Proposed value |
| --- | --- |
| Endpoint | /api/research |
| HTTP method | POST |
| Backend base URL (local development) | http://localhost:8000 |
| Full local endpoint | http://localhost:8000/api/research |
| Purpose | Receive a startup idea, initiate web research and return relevant search results. |
| Request/response format | JSON |

The endpoint and URL above are the proposed interface contract. They are not currently wired into the submitted frontend source.

## 4.5 Request Structure

When the user submits a startup idea, the frontend is expected to send a JSON request similar to the following:

{  "idea": "AI-powered personalised learning platform for college students"}

The backend receives the request, validates the idea and forwards it for processing by the Web Search Agent. The final request model may be extended to include optional structured fields such as idea name, industry, problem, solution and target audience, subject to agreement between the frontend and backend.

## 4.6 Response Structure

After processing the request and retrieving search results through Tavily, the backend is expected to return a structured JSON response similar to the following:

{  "status": "success",  "idea": "AI-powered personalised learning platform for college students",  "results": [    {      "title": "Example Education Platform",      "url": "https://example.com",      "content": "Information about an existing education platform"    }  ]}

This is an illustrative response schema. Actual search results will depend on the information retrieved through Tavily. The frontend should also be prepared to handle an empty results array and structured error responses.

## 4.7 Frontend–Backend Communication Process

The user enters a startup idea in the frontend.

React captures the submitted input and performs client-side validation.

The frontend prepares the data in JSON format.

The JavaScript Fetch API sends an HTTP POST request to the FastAPI backend.

FastAPI receives and validates the request.

The backend invokes the Agent Coordinator.

The Agent Coordinator invokes the Web Search Agent, which retrieves relevant information using Tavily.

The backend processes the search results and prepares a JSON response.

The response is returned to the frontend.

The frontend renders the returned search results and source links in the research dashboard.

In the current ZIP, the page flow and result dashboard are present, but steps involving Fetch, FastAPI and Tavily remain to be connected.

## 4.8 CORS, Configuration and Security Considerations

During local development, the frontend development server and FastAPI backend normally run on different ports. The backend should therefore be configured with an appropriate Cross-Origin Resource Sharing (CORS) policy that allows the frontend development origin. Production configuration should allow only the required deployed frontend origin.

Tavily API keys and any LLM credentials must remain on the backend and must never be embedded in React source files or exposed to the browser.

The frontend should use a configurable backend base URL rather than hard-coding a developer-specific address.

Requests should include suitable error handling for non-success HTTP responses and network failures.

The backend should validate and limit user input before sending queries to external services.

Sensitive request data and API credentials should not be written to client-side logs.

# 5. Frontend Implementation Based on the Submitted ZIP

## 5.1 Project Structure

The relevant application files in the submitted archive are organised as follows. Build output and version-control internals are omitted from this summary.

WorthIt AI/└── frontend/    ├── package.json    ├── package-lock.json    ├── vite.config.js    ├── index.html    ├── public/    │   └── favicon.svg    └── src/        ├── main.jsx        ├── App.jsx        ├── index.css        ├── additions.css        ├── components/        │   ├── Navbar.jsx        │   └── Footer.jsx        ├── data/        │   ├── IdeaContext.jsx        │   ├── sampleData.js        │   └── validation.js        └── pages/            ├── HomePage.jsx            ├── SubmitPage.jsx            ├── ExtractionPage.jsx            └── ResultsPage.jsx

## 5.2 Technologies and Libraries

| Technology | Role in the frontend |
| --- | --- |
| React 18 | Builds the user interface using reusable components and page-level components. |
| JavaScript (ES modules) | Implements form behaviour, validation, state updates and UI interactions. |
| Vite 6 | Provides the frontend development server and production build tooling. |
| React Router DOM 6 | Provides client-side navigation between Home, Submit, Extraction and Results pages. |
| CSS | Defines the visual design, layout, responsive behaviour and page styling. |
| Lucide React | Provides icons used throughout the interface. |

## 5.3 Page-Level Functionality

### 5.3.1 Home Page

The home page introduces WorthIt AI and presents the application as a startup idea exploration tool. It contains a hero section, a primary action to validate an idea, a 'How It Works' section with three steps (Share Your Idea, Explore the Market and Discover Opportunities), benefits and an About section. The page labels the experience as a Milestone 1 prototype.

### 5.3.2 Submit Page

The submission page collects information about the proposed startup idea. The source includes quick and guided form validation modes and industry choices such as Education & Learning, Health & Wellness, Finance & FinTech, E-commerce & Retail, Productivity & Tools, Food & Nutrition, AI & Machine Learning and Other. The validation helper checks that the idea description is present and between 20 and 2,000 characters; the guided form also checks required fields such as name, problem, solution and audience. The form flow stores values in the shared IdeaContext and navigates to the extraction screen.

### 5.3.3 Extraction / Review Page

The extraction page presents the idea name, industry, identified problem, proposed solution and target audience for review. Users can edit selected fields before continuing. The supplied implementation imports SAMPLE_EXTRACTION from sampleData.js and uses a timed loading animation to simulate an understanding/extraction stage. The page explicitly explains that the live product would call an AI backend, while the current prototype uses sample content.

### 5.3.4 Results Page

The results page is a market research dashboard. It includes a research overview, market-related insight cards, existing-solution cards, qualitative research signals, a plain-English explanation of what the findings could mean, questions to explore next, a future milestone roadmap and a research-quality/disclaimer section. The page includes an explicit prototype notice that all results are sample data and that no real web search has been performed.

## 5.4 State Management and Navigation

App.jsx wraps the page routes in an IdeaProvider. IdeaContext.jsx stores the current idea fields and provides update/reset functions. The routes defined in App.jsx are '/', '/submit', '/extraction' and '/results'. This allows idea details to be shared across the prototype screens without a backend or database.

## 5.5 Sample Data and Transparency

The file src/data/sampleData.js contains sample idea-extraction content and sample market-research results. The example idea is an AI-powered personalised learning platform for college students. Its sample research content refers to existing products such as Coursera, Khan Academy, Duolingo and Notion AI, along with illustrative market insights and qualitative research signals.

The sample data is explicitly labelled as demonstration content. It includes a note that market-size figures, CAGR and revenue data are not available in the prototype and that users should inspect original sources before making business decisions. The research metadata also identifies the Tavily agent as simulated. These values must not be presented as live search findings or independently verified market evidence.

## 5.6 Mobile and Responsive Interface

The frontend source includes responsive styling and a mobile navigation menu. The layout is designed to adapt to smaller screen widths. Actual device testing should still be performed on representative Android and iOS browsers before claiming cross-device verification.

## 5.7 Running the Frontend Locally

The package.json file and Vite configuration are located inside the frontend directory, not at the root of the ZIP. Therefore, npm commands must be executed from that directory.

cd "WorthIt AI\frontend"npm installnpm run dev

To access the Vite development server from a phone connected to the same Wi-Fi network, run:

npm run dev -- --host 0.0.0.0

Then open the Network URL printed by Vite in the phone browser. This tests the frontend development server; it does not establish a working backend connection.

# 6. Current Implementation Status and Scope

The following table separates what can be verified directly from the submitted frontend archive from the proposed or future functionality.

| Component / capability | Status based on supplied ZIP | Notes |
| --- | --- | --- |
| React frontend application | Implemented | React 18 and Vite project under frontend/. |
| Home page and navigation | Implemented | Home, Submit, Extraction and Results routes. |
| Idea submission interface | Implemented in prototype | Quick/guided form flow and client-side validation helpers. |
| Shared idea state | Implemented in prototype | React Context; in-memory state only. |
| Idea extraction using an LLM | Simulated | Extraction page uses local sample data and timed loading. |
| Editable idea review | Implemented in prototype | Selected extracted fields can be edited. |
| Market research dashboard UI | Implemented in prototype | Dashboard components and layout are present. |
| Live Tavily web search | Not implemented in supplied ZIP | Sample results are loaded from sampleData.js. |
| FastAPI backend and REST endpoint | Not included in supplied ZIP | Backend must be reviewed separately. |
| Frontend Fetch API integration | Not implemented in supplied ZIP | No fetch/axios/backend request found in the frontend source. |
| Market Research Agent | Planned | No independent agent implementation in frontend. |
| Competitor Analysis Agent | Planned | Sample competitor cards are not live agent output. |
| Customer Demand Agent | Planned | Qualitative sample signals are demonstration content. |
| Final Validation Agent | Planned | No generated final validation report in the supplied frontend. |
| Agent Coordinator | Planned | No orchestration implementation in the supplied frontend. |
| Database persistence | Planned | The frontend state is not persistent across sessions. |

| IMPORTANT FOR MENTOR REVIEW  The frontend prototype demonstrates the user experience and the intended presentation of results. It should not be described as a completed live AI validation system. The FastAPI backend, Tavily search, LLM extraction, agent orchestration and database are separate implementation tasks unless verified in another project repository. |
| --- |

## 6.1 Milestone 1 Scope

The intended Milestone 1 objective is to establish the first working end-to-end research capability: accept a startup idea, retrieve relevant information through the Web Search Agent and Tavily, structure the response and display it in the frontend. The supplied ZIP currently establishes the frontend prototype and sample dashboard for this workflow. The live integration remains to be completed and tested.

## 6.2 Expected Milestone 1 Deliverables

Frontend interface for submitting a startup idea.

FastAPI endpoint for receiving and validating the idea.

Python Web Search Agent integrated with Tavily.

Structured JSON response containing relevant search results and source URLs.

Frontend integration to call the backend and display actual returned results.

Basic handling of invalid input, API errors, rate limits and empty results.

End-to-end testing using multiple startup-idea examples.

# 7. Planned Development Roadmap

The frontend sample roadmap and the proposed agent architecture indicate an incremental implementation plan. The following roadmap consolidates those planned capabilities without presenting them as already completed.

| Milestone / phase | Planned functionality | Expected outcome |
| --- | --- | --- |
| Milestone 1 | Frontend prototype; FastAPI integration; Web Search Agent using Tavily; display actual search results | Working idea submission-to-web-research flow. |
| Milestone 2 | Market opportunity and customer segmentation; competitor discovery and comparison | Structured market and competitor insights. |
| Milestone 3 | SWOT and risk analysis; MVP feature recommendations; go-to-market strategy; customer-demand analysis | Broader evaluation of the idea and actionable planning insights. |
| Milestone 4 | Final Validation Agent; consolidation of agent outputs; complete validation report and download capability | Comprehensive report that can be reviewed and shared. |

The exact milestone allocation and delivery dates should be confirmed with the internship mentor and team. The roadmap describes planned work and may be adjusted as implementation progresses.

## 7.1 Suggested Integration Sequence

Agree on the request and response schema between frontend and backend.

Implement the FastAPI /api/research endpoint and input validation.

Implement the Tavily-backed Web Search Agent and keep API credentials on the server.

Test the backend independently with representative startup ideas.

Connect the React submission flow to the backend using Fetch API.

Replace the sample results in the dashboard with API response data while retaining clear loading, empty and error states.

Add automated or repeatable integration tests for the end-to-end workflow.

Introduce additional specialised agents and orchestration in later milestones.

# 8. Conclusion

WorthIt AI is designed as an AI-assisted startup idea exploration and validation platform. Its proposed architecture separates the presentation layer, backend application layer, agent layer, external API layer and data storage layer. This modular approach supports incremental implementation and future expansion.

The submitted ZIP provides a React-based frontend prototype with four main routes: Home, Submit, Extraction and Results. It includes responsive interface elements, client-side form validation, shared idea state, editable idea-review fields and a structured market-research dashboard. The extraction and research content currently use sample data for demonstration.

The next major technical step is to connect the frontend to the Python FastAPI backend and implement the Tavily-powered Web Search Agent so that the application can retrieve and display real search results. The Market Research, Competitor Analysis, Customer Demand and Final Validation agents, together with the Agent Coordinator and persistent storage, form the planned future development scope.

By clearly separating the existing prototype from planned integrations, the project can be reviewed transparently and extended in a structured manner throughout the internship.

# Appendix A. Example API Payloads

## A.1 Proposed request

{  "idea": "AI-powered personalised learning platform for college students"}

## A.2 Proposed successful response

{  "status": "success",  "idea": "AI-powered personalised learning platform for college students",  "results": [    {      "title": "Example Education Platform",      "url": "https://example.com",      "content": "Information about an existing education platform"    }  ]}

## A.3 Illustrative error response

{  "status": "error",  "message": "The research request could not be completed. Please try again."}

The error response above is a suggested example for consistent frontend handling; the final backend contract should define the exact fields and HTTP status codes.

# Appendix B. Technical Notes and Verification Boundaries

Source inspected: WorthIt AI.zip, specifically the frontend/ directory and its package configuration, React application, page components, shared context, validation helpers and sample data.

The frontend package is named worthit-ai and declares React 18.3.1, React DOM 18.3.1, React Router DOM 6.28.0, Lucide React 0.469.0 and Vite 6.0.5 (version ranges as declared in package.json).

The Vite project root is frontend/. Running npm commands from the outer WorthIt AI directory will fail because package.json is located inside frontend/.

The frontend source imports SAMPLE_EXTRACTION and SAMPLE_RESULTS from src/data/sampleData.js. The sample content explicitly states that no real web search has been performed.

The frontend archive does not establish the implementation status of a separate backend repository. Backend claims should be updated only after that source code and its running endpoints have been reviewed.

The document intentionally retains the original system idea, architecture layers, agent names, responsibilities, workflow and proposed API contract while updating the frontend technology and implementation status to match the ZIP.
