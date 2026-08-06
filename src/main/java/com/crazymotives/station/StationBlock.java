package com.crazymotives.station;

import com.mojang.serialization.MapCodec;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.item.context.BlockPlaceContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.EntityBlock;
import net.minecraft.world.level.block.HorizontalDirectionalBlock;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.BlockEntityTicker;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.level.block.state.properties.BooleanProperty;
import net.minecraft.world.level.redstone.Orientation;
import org.jspecify.annotations.Nullable;

/**
 * A minecart station.
 *
 * <p>Place it directly under a rail (or right next to one, at the same height).
 * While the station is <em>not</em> powered it grabs every minecart that rolls
 * into its catchment area, zeroes the cart's horizontal velocity and keeps it
 * parked. As soon as the station receives a redstone signal the cart is
 * released with a launch impulse pointing in the station's {@link #FACING}
 * direction (the direction the player was facing when the block was placed).
 *
 * <p>The block emits a full comparator signal while it holds at least one cart.
 *
 * <p>All of the per-tick work lives in {@link StationBlockEntity}; the block
 * itself is a plain full block, so worlds without stations pay nothing.
 */
public class StationBlock extends HorizontalDirectionalBlock implements EntityBlock {

	public static final MapCodec<StationBlock> CODEC = simpleCodec(StationBlock::new);
	public static final BooleanProperty POWERED = BlockStateProperties.POWERED;

	public StationBlock(Properties properties) {
		super(properties);
		this.registerDefaultState(this.stateDefinition.any()
				.setValue(FACING, Direction.NORTH)
				.setValue(POWERED, Boolean.FALSE));
	}

	@Override
	protected MapCodec<StationBlock> codec() {
		return CODEC;
	}

	@Override
	protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> builder) {
		builder.add(FACING, POWERED);
	}

	@Override
	public BlockState getStateForPlacement(BlockPlaceContext context) {
		// Launch direction = where the player is looking when placing.
		return this.defaultBlockState()
				.setValue(FACING, context.getHorizontalDirection())
				.setValue(POWERED, context.getLevel().hasNeighborSignal(context.getClickedPos()));
	}

	@Override
	protected void onPlace(BlockState state, Level level, BlockPos pos, BlockState oldState, boolean movedByPiston) {
		super.onPlace(state, level, pos, oldState, movedByPiston);
		if (!level.isClientSide()) {
			boolean signal = level.hasNeighborSignal(pos);
			if (state.getValue(POWERED) != signal) {
				level.setBlock(pos, state.setValue(POWERED, signal), Block.UPDATE_ALL);
			}
		}
	}

	@Override
	protected void neighborChanged(BlockState state, Level level, BlockPos pos, Block block,
			@Nullable Orientation orientation, boolean movedByPiston) {
		if (level.isClientSide()) {
			return;
		}
		boolean signal = level.hasNeighborSignal(pos);
		if (state.getValue(POWERED) != signal) {
			level.setBlock(pos, state.setValue(POWERED, signal), Block.UPDATE_ALL);
		}
	}

	// ---------------------------------------------------------------- comparator

	@Override
	protected boolean hasAnalogOutputSignal(BlockState state) {
		return true;
	}

	@Override
	protected int getAnalogOutputSignal(BlockState state, Level level, BlockPos pos, Direction direction) {
		return level.getBlockEntity(pos) instanceof StationBlockEntity station && station.isHolding() ? 15 : 0;
	}

	// ---------------------------------------------------------------- block entity

	@Override
	public @Nullable BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
		return new StationBlockEntity(pos, state);
	}

	@Override
	@SuppressWarnings("unchecked")
	public <T extends BlockEntity> @Nullable BlockEntityTicker<T> getTicker(Level level, BlockState state,
			BlockEntityType<T> type) {
		if (level.isClientSide() || type != ModStation.STATION_BLOCK_ENTITY) {
			return null;
		}
		return (BlockEntityTicker<T>) (BlockEntityTicker<StationBlockEntity>) StationBlockEntity::serverTick;
	}
}
