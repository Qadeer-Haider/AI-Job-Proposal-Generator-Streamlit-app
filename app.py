import streamlit as st
import requests
import json
import time

# Configure page settings
st.set_page_config(
    page_title="AI Job Proposal Generator",
    page_icon="📝",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# Custom CSS for modern, minimal design
st.markdown("""
    <style>
    /* Main container styling */
    .main {
        padding: 2rem 1rem;
    }
    
    /* Header styling */
    h1 {
        font-weight: 700;
        font-size: 2.5rem;
        margin-bottom: 0.5rem;
        color: #1f2937;
    }
    
    .subtitle {
        font-size: 1.1rem;
        color: #6b7280;
        margin-bottom: 2.5rem;
    }
    
    /* Input field styling */
    .stTextInput > div > div > input,
    .stTextArea > div > div > textarea {
        border-radius: 8px;
        border: 1.5px solid #e5e7eb;
        padding: 0.75rem;
        font-size: 1rem;
    }
    
    .stTextInput > div > div > input:focus,
    .stTextArea > div > div > textarea:focus {
        border-color: #3b82f6;
        box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
    }
    
    /* Button styling */
    .stButton > button {
        background-color: #3b82f6;
        color: white;
        border-radius: 8px;
        padding: 0.75rem 2rem;
        font-weight: 600;
        border: none;
        width: 100%;
        font-size: 1.05rem;
        transition: all 0.2s;
    }
    
    .stButton > button:hover {
        background-color: #2563eb;
        box-shadow: 0 4px 12px rgba(59, 130, 246, 0.3);
    }
    
    /* Success/Result container */
    .success-container {
        background-color: #f0f9ff;
        border-left: 4px solid #3b82f6;
        padding: 1.5rem;
        border-radius: 8px;
        margin-top: 2rem;
        white-space: pre-wrap;
        line-height: 1.6;
    }
    
    /* Error message styling */
    .stAlert {
        border-radius: 8px;
    }
    
    /* Spacing improvements */
    .element-container {
        margin-bottom: 1.5rem;
    }
    </style>
""", unsafe_allow_html=True)

# Initialize session state
if 'proposal_generated' not in st.session_state:
    st.session_state.proposal_generated = False
if 'proposal_text' not in st.session_state:
    st.session_state.proposal_text = ""

def call_backend_api(job_title: str, job_description: str, api_endpoint: str, poll_endpoint: str = None) -> dict:
    """
    Send job details to backend API and return the response.
    
    Args:
        job_title: The job title
        job_description: The full job description
        api_endpoint: The backend API endpoint URL
        poll_endpoint: Optional endpoint to poll for results (if async workflow)
        
    Returns:
        dict with 'success' (bool) and either 'data' or 'error'
    """
    try:
        payload = {
            "job_title": job_title,
            "job_description": job_description
        }
        
        headers = {
            "Content-Type": "application/json"
        }
        
        response = requests.post(
            api_endpoint,
            json=payload,
            headers=headers,
            timeout=120  # 120 second timeout for AI processing
        )
        
        response.raise_for_status()
        
        # Parse response
        try:
            response_data = response.json()
        except:
            response_data = response.text
        
        # Check if this is just an acknowledgment (async workflow)
        if isinstance(response_data, dict) and response_data.get('message') == 'Workflow was started':
            return {
                "success": False,
                "error": "Backend is configured for async processing. The proposal will be generated in the background. Please check your n8n workflow output or configure a synchronous endpoint."
            }
        
        # Extract the actual proposal from various response formats
        proposal_text = None
        
        # Handle list response: [{'output': {'proposal': '...'}}]
        if isinstance(response_data, list) and len(response_data) > 0:
            response_data = response_data[0]
        
        if isinstance(response_data, dict):
            # Handle nested output structure: {'output': {'proposal': '...'}}
            if 'output' in response_data and isinstance(response_data['output'], dict):
                nested_output = response_data['output']
                proposal_text = (
                    nested_output.get('proposal') or 
                    nested_output.get('result') or 
                    nested_output.get('text') or
                    nested_output.get('content')
                )
            
            # Try top-level common field names if not found in nested
            if not proposal_text:
                proposal_text = (
                    response_data.get('proposal') or 
                    response_data.get('result') or 
                    response_data.get('output') or
                    response_data.get('text') or
                    response_data.get('content')
                )
            
            # If still no standard field, convert entire dict to string
            if not proposal_text:
                proposal_text = json.dumps(response_data, indent=2)
        else:
            proposal_text = str(response_data)
        
        return {
            "success": True,
            "data": proposal_text
        }
        
    except requests.exceptions.Timeout:
        return {
            "success": False,
            "error": "Request timed out. The AI is taking longer than expected. Please try again."
        }
    except requests.exceptions.ConnectionError:
        return {
            "success": False,
            "error": "Could not connect to the backend API. Please check the endpoint URL."
        }
    except requests.exceptions.HTTPError as e:
        return {
            "success": False,
            "error": f"API returned an error: {e.response.status_code} - {e.response.text}"
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"An unexpected error occurred: {str(e)}"
        }

# Main UI
st.title("📝 AI Job Proposal Generator")
st.markdown('<p class="subtitle">Generate personalized job proposals powered by AI</p>', unsafe_allow_html=True)

# API Endpoint Configuration
with st.expander("⚙️ API Configuration", expanded=False):
    st.info("**Important:** Your n8n workflow must return the generated proposal synchronously, not just a 'Workflow was started' message.")
    
    api_endpoint = st.text_input(
        "Backend API Endpoint",
        value="https://your-n8n-webhook-url.com/webhook/generate-proposal",
        help="Enter your n8n webhook URL that returns the proposal synchronously"
    )
    
    st.markdown("""
    **n8n Webhook Configuration Tips:**
    - Use **"Respond to Webhook"** node at the end of your workflow
    - Set it to **"When Last Node Finishes"** mode
    - The webhook should wait for the AI to generate the proposal before responding
    - Response should include the proposal text in a field like 'proposal', 'result', or 'text'
    """)

st.markdown("---")

# Input Section
st.subheader("Job Details")

job_title = st.text_input(
    "Job Title *",
    placeholder="e.g. Computer Vision Engineer",
    help="Enter the exact job title from the posting"
)

job_description = st.text_area(
    "Job Description *",
    placeholder="Paste the full job description here...",
    height=250,
    help="Include all relevant details: responsibilities, requirements, qualifications, etc."
)

st.markdown("<br>", unsafe_allow_html=True)

# Generate Button
col1, col2, col3 = st.columns([1, 2, 1])
with col2:
    generate_button = st.button("🚀 Generate Proposal", use_container_width=True)

# Handle form submission
if generate_button:
    # Validation
    if not job_title.strip():
        st.error("⚠️ Please enter a job title.")
    elif not job_description.strip():
        st.error("⚠️ Please enter a job description.")
    elif not api_endpoint.strip():
        st.error("⚠️ Please configure the API endpoint in the settings above.")
    else:
        # Show loading state
        with st.spinner("🤖 Generating your personalized proposal... This may take up to 2 minutes."):
            # Call backend API
            result = call_backend_api(job_title, job_description, api_endpoint)
            
            if result["success"]:
                st.session_state.proposal_generated = True
                # Ensure proposal_text is always a string
                proposal_data = result["data"]
                if isinstance(proposal_data, list):
                    proposal_data = str(proposal_data[0]) if proposal_data else ""
                st.session_state.proposal_text = str(proposal_data) if proposal_data else ""
                st.success("✅ Proposal generated successfully!")
            else:
                st.error(f"❌ {result['error']}")

# Display generated proposal
if st.session_state.proposal_generated and st.session_state.proposal_text:
    st.markdown("---")
    st.subheader("✨ Generated Proposal")
    
    # Display the proposal in a styled container
    st.text_area(
        "Your Proposal",
        value=st.session_state.proposal_text,
        height=400,
        label_visibility="collapsed"
    )
    
    # Download button
    st.download_button(
        label="📥 Download Proposal",
        data=st.session_state.proposal_text,
        file_name=f"job_proposal_{job_title.replace(' ', '_').lower()}.txt",
        mime="text/plain",
        use_container_width=True
    )
    
    st.markdown("<br>", unsafe_allow_html=True)
    
    # Action buttons
    col1, col2 = st.columns(2)
    with col1:
        if st.button("📋 Copy to Clipboard", use_container_width=True):
            st.code(st.session_state.proposal_text, language=None)
            st.info("👆 Select and copy the text above")
    
    with col2:
        if st.button("🔄 Generate New", use_container_width=True):
            st.session_state.proposal_generated = False
            st.session_state.proposal_text = ""
            st.rerun()

# Footer
st.markdown("<br><br>", unsafe_allow_html=True)
st.markdown("---")
st.markdown(
    '<p style="text-align: center; color: #9ca3af; font-size: 0.9rem;">Powered by AI • Built with Streamlit</p>',
    unsafe_allow_html=True
)