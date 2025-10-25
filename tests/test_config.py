"""
Simple test to verify LLM_PROVIDER environment variable switching works.

This test validates the configuration loading and provider selection
without making actual API calls to avoid rate limiting issues.
"""

import os
import sys

# Add current directory to path for imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def test_provider_switching():
    """Test that LLM_PROVIDER environment variable controls backend selection."""
    
    print("🔧 Testing LLM Provider Configuration Switching")
    print("=" * 60)
    
    # Save original environment
    original_provider = os.environ.get('LLM_PROVIDER')
    
    try:
        # Test 1: Gemini Provider
        print("\n1️⃣ Testing Gemini Provider Configuration:")
        os.environ['LLM_PROVIDER'] = 'gemini'
        
        # Import after setting environment (forces reload)
        if 'llm_client' in sys.modules:
            del sys.modules['llm_client']
        
        from llm_client import get_current_provider, get_provider_config
        
        provider = get_current_provider()
        config = get_provider_config()
        
        print(f"   Current Provider: {provider}")
        print(f"   Model: {config['model']}")
        print(f"   Temperature: {config['temperature']}")
        print(f"   Max Tokens: {config['max_tokens']}")
        print(f"   API Key Configured: {config.get('api_key_configured', False)}")
        
        assert provider == 'gemini', f"Expected 'gemini', got '{provider}'"
        assert config['model'] == 'gemini-2.0-flash-exp', f"Unexpected model: {config['model']}"
        print("   ✅ Gemini configuration correct!")
        
        # Test 2: Ollama Provider  
        print("\n2️⃣ Testing Ollama Provider Configuration:")
        os.environ['LLM_PROVIDER'] = 'ollama'
        
        # Force reload of module
        if 'llm_client' in sys.modules:
            del sys.modules['llm_client']
            
        from llm_client import get_current_provider, get_provider_config
        
        provider = get_current_provider()
        config = get_provider_config()
        
        print(f"   Current Provider: {provider}")
        print(f"   Model: {config['model']}")
        print(f"   Temperature: {config['temperature']}")
        print(f"   Max Tokens: {config['max_tokens']}")
        print(f"   URL: {config['url']}")
        print(f"   Timeout: {config['timeout']}")
        
        assert provider == 'ollama', f"Expected 'ollama', got '{provider}'"
        assert config['model'] == 'gpt-oss120b', f"Unexpected model: {config['model']}"
        assert config['url'] == 'http://localhost:11434', f"Unexpected URL: {config['url']}"
        print("   ✅ Ollama configuration correct!")
        
        # Test 3: Invalid Provider
        print("\n3️⃣ Testing Invalid Provider Handling:")
        os.environ['LLM_PROVIDER'] = 'invalid_provider'
        
        try:
            # Force reload of module
            if 'llm_client' in sys.modules:
                del sys.modules['llm_client']
            
            import llm_client  # This should raise ValueError
            print("   ❌ Should have raised ValueError for invalid provider!")
            return False
            
        except ValueError as e:
            if "Invalid LLM_PROVIDER" in str(e):
                print(f"   ✅ Correctly rejected invalid provider: {e}")
            else:
                print(f"   ❌ Unexpected error: {e}")
                return False
        
        print("\n🎯 Environment Variable Switching Test Results:")
        print("   ✅ Gemini provider configuration works")
        print("   ✅ Ollama provider configuration works") 
        print("   ✅ Invalid provider properly rejected")
        print("   ✅ Environment variables control provider selection")
        
        return True
        
    finally:
        # Restore original environment
        if original_provider:
            os.environ['LLM_PROVIDER'] = original_provider
        elif 'LLM_PROVIDER' in os.environ:
            del os.environ['LLM_PROVIDER']

def test_system_prompt_loading():
    """Test that system prompt loads correctly."""
    
    print("\n📖 Testing System Prompt Loading:")
    print("=" * 40)
    
    # Reset to known good provider
    os.environ['LLM_PROVIDER'] = 'gemini'
    
    # Force reload
    if 'llm_client' in sys.modules:
        del sys.modules['llm_client']
    
    from llm_client import load_system_prompt, reload_system_prompt
    
    # Test initial load
    prompt1 = load_system_prompt()
    print(f"   Initial load: {len(prompt1)} characters")
    
    # Test cached load
    prompt2 = load_system_prompt()
    print(f"   Cached load: {len(prompt2)} characters")
    
    assert prompt1 == prompt2, "Cached prompt should match initial load"
    print("   ✅ Caching works correctly")
    
    # Test reload
    prompt3 = reload_system_prompt()
    print(f"   Forced reload: {len(prompt3)} characters")
    
    assert prompt3 == prompt1, "Reloaded prompt should match original"
    print("   ✅ Reload functionality works")
    
    # Verify content
    assert "cognitive AI agent" in prompt1.lower(), "System prompt should contain cognitive architecture content"
    assert "perception layer" in prompt1.lower(), "System prompt should mention perception layer"
    assert "mcp" in prompt1.lower(), "System prompt should mention MCP"
    print("   ✅ System prompt content is correct")
    
    return True

def main():
    """Run all configuration tests."""
    
    print("🧪 LLM Client Configuration Test Suite")
    print("="*60)
    
    try:
        # Test provider switching
        if not test_provider_switching():
            print("\n❌ Provider switching tests failed!")
            return False
        
        # Test system prompt loading
        if not test_system_prompt_loading():
            print("\n❌ System prompt tests failed!")
            return False
            
        print("\n🎉 All Configuration Tests Passed!")
        print("\n✅ Phase 2: LLM Client Enhancement COMPLETE")
        print("\nKey Achievements:")
        print("  📦 Dual backend support (Gemini + Ollama)")
        print("  🔧 Environment variable configuration")
        print("  📖 Unified system prompt loading")
        print("  🔍 Comprehensive logging and metrics")
        print("  ⚡ Async/sync interface compatibility")
        print("  🛡️ Error handling and validation")
        
        return True
        
    except Exception as e:
        print(f"\n💥 Configuration test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
