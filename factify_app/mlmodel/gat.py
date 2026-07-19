import torch
from torch import nn
from torch.nn import functional as F


class SimpleGATLayer(nn.Module):
    def __init__(self, input_dim, output_dim, dropout=0.2):
        super().__init__()
        self.linear = nn.Linear(input_dim, output_dim, bias=False)
        self.attention_source = nn.Parameter(torch.empty(output_dim))
        self.attention_target = nn.Parameter(torch.empty(output_dim))
        self.dropout = nn.Dropout(dropout)

        nn.init.xavier_uniform_(self.linear.weight)
        nn.init.xavier_uniform_(self.attention_source.unsqueeze(0))
        nn.init.xavier_uniform_(self.attention_target.unsqueeze(0))

    def forward(self, features, edge_index):
        node_count = features.size(0)
        transformed = self.linear(features)

        source_nodes = edge_index[0]
        target_nodes = edge_index[1]

        attention_logits = (
            (transformed[source_nodes] * self.attention_source).sum(dim=1)
            + (transformed[target_nodes] * self.attention_target).sum(dim=1)
        )
        attention_logits = F.leaky_relu(attention_logits, negative_slope=0.2)

        target_max = torch.full(
            (node_count,),
            -torch.inf,
            dtype=attention_logits.dtype,
            device=attention_logits.device,
        )
        target_max.scatter_reduce_(
            0,
            target_nodes,
            attention_logits,
            reduce="amax",
            include_self=True,
        )

        exp_attention = torch.exp(attention_logits - target_max[target_nodes])
        target_sum = torch.zeros(
            node_count,
            dtype=attention_logits.dtype,
            device=attention_logits.device,
        )
        target_sum.index_add_(0, target_nodes, exp_attention)

        attention_weights = exp_attention / target_sum[target_nodes].clamp_min(1e-12)

        attention_weights = self.dropout(attention_weights)
        output = torch.zeros_like(transformed)
        output.index_add_(
            0,
            target_nodes,
            transformed[source_nodes] * attention_weights.unsqueeze(1),
        )

        return output


class FactifyGAT(nn.Module):
    def __init__(self, input_dim, hidden_dim, output_dim, dropout=0.2):
        super().__init__()
        self.gat1 = SimpleGATLayer(input_dim, hidden_dim, dropout=dropout)
        self.gat2 = SimpleGATLayer(hidden_dim, output_dim, dropout=dropout)
        self.dropout = nn.Dropout(dropout)

    def forward(self, features, edge_index):
        x = self.gat1(features, edge_index)
        x = F.elu(x)
        x = self.dropout(x)
        x = self.gat2(x, edge_index)
        return x
