/**
 * Custom Expo Router entrypoint for React Native (Hermes).
 *
 * livekit-client >= 2.10 declares `class DeferrableMapAbortError extends DOMException`
 * at module evaluation time, before app/_layout.tsx or registerGlobals() runs.
 * Hermes does not provide globalThis.DOMException natively, so we register a
 * spec-compatible shim before loading expo-router/entry.
 */
(function installDomExceptionShim() {
  if (typeof globalThis.DOMException !== 'undefined') {
    return;
  }

  const DOM_EXCEPTION_CODES = {
    IndexSizeError: 1,
    HierarchyRequestError: 3,
    WrongDocumentError: 4,
    InvalidCharacterError: 5,
    NoModificationAllowedError: 7,
    NotFoundError: 8,
    NotSupportedError: 9,
    InUseAttributeError: 10,
    InvalidStateError: 11,
    SyntaxError: 12,
    InvalidModificationError: 13,
    NamespaceError: 14,
    InvalidAccessError: 15,
    TypeMismatchError: 17,
    SecurityError: 18,
    NetworkError: 19,
    AbortError: 20,
    URLMismatchError: 21,
    QuotaExceededError: 22,
    TimeoutError: 23,
    InvalidNodeTypeError: 24,
    DataCloneError: 25,
  };

  class HermesDOMException extends Error {
    constructor(message = '', name = 'Error') {
      const normalizedMessage = message === undefined ? '' : String(message);
      const normalizedName = name === undefined ? 'Error' : String(name);
      super(normalizedMessage);
      this.name = normalizedName;
      this.message = normalizedMessage;
      this.code = DOM_EXCEPTION_CODES[normalizedName] ?? 0;
      if (typeof Object.setPrototypeOf === 'function' && typeof new.target === 'function') {
        Object.setPrototypeOf(this, new.target.prototype);
      }
    }
  }

  HermesDOMException.INDEX_SIZE_ERR = 1;
  HermesDOMException.DOMSTRING_SIZE_ERR = 2;
  HermesDOMException.HIERARCHY_REQUEST_ERR = 3;
  HermesDOMException.WRONG_DOCUMENT_ERR = 4;
  HermesDOMException.INVALID_CHARACTER_ERR = 5;
  HermesDOMException.NO_DATA_ALLOWED_ERR = 6;
  HermesDOMException.NO_MODIFICATION_ALLOWED_ERR = 7;
  HermesDOMException.NOT_FOUND_ERR = 8;
  HermesDOMException.NOT_SUPPORTED_ERR = 9;
  HermesDOMException.INUSE_ATTRIBUTE_ERR = 10;
  HermesDOMException.INVALID_STATE_ERR = 11;
  HermesDOMException.SYNTAX_ERR = 12;
  HermesDOMException.INVALID_MODIFICATION_ERR = 13;
  HermesDOMException.NAMESPACE_ERR = 14;
  HermesDOMException.INVALID_ACCESS_ERR = 15;
  HermesDOMException.VALIDATION_ERR = 16;
  HermesDOMException.TYPE_MISMATCH_ERR = 17;
  HermesDOMException.SECURITY_ERR = 18;
  HermesDOMException.NETWORK_ERR = 19;
  HermesDOMException.ABORT_ERR = 20;
  HermesDOMException.URL_MISMATCH_ERR = 21;
  HermesDOMException.QUOTA_EXCEEDED_ERR = 22;
  HermesDOMException.TIMEOUT_ERR = 23;
  HermesDOMException.INVALID_NODE_TYPE_ERR = 24;
  HermesDOMException.DATA_CLONE_ERR = 25;

  globalThis.DOMException = HermesDOMException;
})();

require('expo-router/entry');
