import yaml
import base64
from typing import Dict, List, Optional, Any
from copy import deepcopy

def create_nodeconfig(cluster_name: str, 
                     api_server_endpoint: str, 
                     certificate_authority: str,
                     service_cidr: str) -> Dict[str, Any]:
    """
    Create nodeconfig with ALL required fields per AWS documentation
    """
    config = {
        "apiVersion": "node.eks.aws/v1alpha1",
        "kind": "NodeConfig",
        "spec": {
            "cluster": {
                "name": cluster_name,
                "apiServerEndpoint": api_server_endpoint,
                "certificateAuthority": certificate_authority,
                "cidr": service_cidr
            }
        }
    }
    
    return config

def add_labels(config: Dict[str, Any], labels: Dict[str, str]) -> Dict[str, Any]:
    """Add node labels to configuration"""
    config = deepcopy(config)
    
    if "kubelet" not in config["spec"]:
        config["spec"]["kubelet"] = {}
    if "config" not in config["spec"]["kubelet"]:
        config["spec"]["kubelet"]["config"] = {}
    if "nodeLabels" not in config["spec"]["kubelet"]["config"]:
        config["spec"]["kubelet"]["config"]["nodeLabels"] = {}
        
    config["spec"]["kubelet"]["config"]["nodeLabels"].update(labels)
    return config

def add_taint(config: Dict[str, Any], key: str, effect: str, value: str = None) -> Dict[str, Any]:
    """Add a node taint to configuration"""
    config = deepcopy(config)
    
    if "kubelet" not in config["spec"]:
        config["spec"]["kubelet"] = {}
    if "taints" not in config["spec"]["kubelet"]:
        config["spec"]["kubelet"]["taints"] = []
        
    taint = {"key": key, "effect": effect}
    if value:
        taint["value"] = value
        
    config["spec"]["kubelet"]["taints"].append(taint)
    return config

def set_max_pods(config: Dict[str, Any], max_pods: int) -> Dict[str, Any]:
    """Set maximum pods per node"""
    config = deepcopy(config)
    
    if "kubelet" not in config["spec"]:
        config["spec"]["kubelet"] = {}
    if "config" not in config["spec"]["kubelet"]:
        config["spec"]["kubelet"]["config"] = {}
        
    config["spec"]["kubelet"]["config"]["maxPods"] = max_pods
    return config

def set_system_reserved(config: Dict[str, Any], resources: Dict[str, str]) -> Dict[str, Any]:
    """Set system reserved resources"""
    config = deepcopy(config)
    
    if "kubelet" not in config["spec"]:
        config["spec"]["kubelet"] = {}
    if "config" not in config["spec"]["kubelet"]:
        config["spec"]["kubelet"]["config"] = {}
        
    config["spec"]["kubelet"]["config"]["systemReserved"] = resources
    return config

def set_kube_reserved(config: Dict[str, Any], resources: Dict[str, str]) -> Dict[str, Any]:
    """Set kube reserved resources"""
    config = deepcopy(config)
    
    if "kubelet" not in config["spec"]:
        config["spec"]["kubelet"] = {}
    if "config" not in config["spec"]["kubelet"]:
        config["spec"]["kubelet"]["config"] = {}
        
    config["spec"]["kubelet"]["config"]["kubeReserved"] = resources
    return config

def generate_nodeadm_mime_userdata(cluster_name: str,
                                  api_server_endpoint: str,
                                  certificate_authority: str,
                                  service_cidr: str,
                                  labels: Dict[str, str] = None,
                                  taints: List[Dict[str, str]] = None,
                                  max_pods: int = None,
                                  system_reserved: Dict[str, str] = None,
                                  kube_reserved: Dict[str, str] = None,
                                  boundary: str = "BOUNDARY") -> str:
    """
    Generate MIME multipart user-data with nodeconfig
    Cloud-init processes this automatically - NO manual nodeadm calls
    """
    
    # Create nodeconfig with all required fields
    config = create_nodeconfig(cluster_name, api_server_endpoint, certificate_authority, service_cidr)
    
    # Add optional configurations
    if labels:
        config = add_labels(config, labels)
    
    if taints:
        for taint in taints:
            config = add_taint(config, taint["key"], taint["effect"], taint.get("value"))
    
    if max_pods:
        config = set_max_pods(config, max_pods)
    
    if system_reserved:
        config = set_system_reserved(config, system_reserved)
    
    if kube_reserved:
        config = set_kube_reserved(config, kube_reserved)
    
    # Convert to YAML
    yaml_config = yaml.safe_dump(
        config,
        default_flow_style=False,
        indent=2,
        sort_keys=False,
        width=1000,
        allow_unicode=True
    )
    
    # Generate MIME multipart format (per AWS documentation)
    mime_data = f"""MIME-Version: 1.0
Content-Type: multipart/mixed; boundary="{boundary}"

--{boundary}
Content-Type: application/node.eks.aws

---
{yaml_config}

--{boundary}--"""

    return mime_data

def generate_nodeadm_mime_userdata_base64(cluster_name: str,
                                         api_server_endpoint: str,
                                         certificate_authority: str,
                                         service_cidr: str,
                                         labels: Dict[str, str] = None,
                                         taints: List[Dict[str, str]] = None,
                                         max_pods: int = None,
                                         system_reserved: Dict[str, str] = None,
                                         kube_reserved: Dict[str, str] = None,
                                         boundary: str = "BOUNDARY") -> str:
    """Generate base64 encoded MIME user-data for launch templates"""
    
    mime_data = generate_nodeadm_mime_userdata(
        cluster_name, api_server_endpoint, certificate_authority, service_cidr,
        labels, taints, max_pods, system_reserved, kube_reserved, boundary
    )
    
    return base64.b64encode(mime_data.encode('utf-8')).decode('utf-8')