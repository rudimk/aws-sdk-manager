import yaml
import base64
import boto3
from typing import Dict, List, Optional, Any
from copy import deepcopy

# Taint effects constants
TAINT_NO_SCHEDULE = "NoSchedule"
TAINT_PREFER_NO_SCHEDULE = "PreferNoSchedule" 
TAINT_NO_EXECUTE = "NoExecute"

def create_nodeconfig(cluster_name: str, cluster_endpoint: str = None, 
                     certificate_authority: str = None, region: str = None) -> Dict[str, Any]:
    """Create a basic nodeadm configuration dictionary"""
    config = {
        "apiVersion": "node.eks.aws/v1alpha1",
        "kind": "NodeConfig",
        "metadata": {
            "name": f"{cluster_name}-nodeconfig"
        },
        "spec": {
            "cluster": {
                "name": cluster_name
            }
        }
    }
    
    # Add optional cluster fields
    if cluster_endpoint:
        config["spec"]["cluster"]["endpoint"] = cluster_endpoint
    if certificate_authority:
        config["spec"]["cluster"]["certificateAuthority"] = certificate_authority  
    if region:
        config["spec"]["cluster"]["region"] = region
        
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

def add_label(config: Dict[str, Any], key: str, value: str) -> Dict[str, Any]:
    """Add a single node label to configuration"""
    return add_labels(config, {key: value})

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

def set_max_pods(config: Dict[str, Any], max_pods: int) -> Dict[str, Any]:
    """Set maximum pods per node"""
    config = deepcopy(config)
    
    if "kubelet" not in config["spec"]:
        config["spec"]["kubelet"] = {}
    if "config" not in config["spec"]["kubelet"]:
        config["spec"]["kubelet"]["config"] = {}
        
    config["spec"]["kubelet"]["config"]["maxPods"] = max_pods
    return config

def to_yaml(config: Dict[str, Any]) -> str:
    """Convert configuration dictionary to properly formatted YAML string"""
    return yaml.safe_dump(
        config,
        default_flow_style=False,
        indent=2,
        sort_keys=False,
        width=1000,
        allow_unicode=True,
        encoding=None
    )

def generate_mime_userdata(nodeconfig: Dict[str, Any], boundary: str = "BOUNDARY") -> str:
    """Generate MIME multipart user-data with nodeadm configuration"""
    
    # Convert nodeconfig to YAML
    system_node_config = to_yaml(nodeconfig)
    
    # Create the MIME multipart user-data
    userdata = f"""MIME-Version: 1.0
Content-Type: multipart/mixed; boundary="{boundary}"

--{boundary}
Content-Type: application/node.eks.aws

---
{system_node_config}        
    

--{boundary}--"""

    return userdata

def generate_mime_userdata_base64(nodeconfig: Dict[str, Any], boundary: str = "BOUNDARY") -> str:
    """Generate base64 encoded MIME multipart user-data for launch templates"""
    userdata = generate_mime_userdata(nodeconfig, boundary)
    return base64.b64encode(userdata.encode('utf-8')).decode('utf-8')

def generate_mime_userdata_with_scripts(nodeconfig: Dict[str, Any], 
                                       additional_scripts: List[str] = None,
                                       boundary: str = "BOUNDARY") -> str:
    """Generate MIME multipart user-data with nodeadm config AND additional shell scripts"""
    
    # Convert nodeconfig to YAML
    system_node_config = to_yaml(nodeconfig)
    
    # Start building the MIME multipart content
    userdata = f"""MIME-Version: 1.0
Content-Type: multipart/mixed; boundary="{boundary}"

--{boundary}
Content-Type: application/node.eks.aws

---
{system_node_config}        
    
"""

    # Add additional shell scripts if provided
    if additional_scripts:
        for script in additional_scripts:
            userdata += f"""
--{boundary}
Content-Type: text/x-shellscript; charset="us-ascii"

#!/bin/bash
{script}

"""

    # Close the MIME boundary
    userdata += f"\n--{boundary}--"
    
    return userdata
